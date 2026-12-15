import json
from contextlib import contextmanager
from threading import Event

import httpx

from app.database import get_db
from app.main import app
from app.models import Job, WorkspacePreferences


@contextmanager
def database():
    generator = app.dependency_overrides[get_db]()
    try:
        yield next(generator)
    finally:
        generator.close()


def profile(client, **changes):
    body = {"name": "Alex", "email": "alex@example.com", "skills": ["React", "JavaScript", "Pottery"],
            "preferred_roles": ["Frontend Developer"], "minimum_score": 45,
            "projects": [{"name": "Dashboard", "description": "React JavaScript dashboard", "technologies": "React", "url": ""},
                         {"name": "Ceramics", "description": "Handmade ceramics", "technologies": "Clay", "url": ""}],
            "experience": "Built React dashboards.\n\nCreated ceramics.", "education": "B.Tech CSE"}
    body.update(changes)
    assert client.put("/api/resume", json=body).status_code == 200
    with database() as db:
        db.get(Job, 1).is_fictional = False
        db.commit()


def prefs(client, **changes):
    body = {"display_name": "Alex", "onboarded": True, **changes}
    response = client.put("/api/workspace", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_preferences_persist_but_credentials_never_enter_database_or_responses(client):
    prefs(client, company_priority="startups", avatar_color="indigo")
    assert client.put("/api/workspace/credentials", json={"ai_key": "private-personal-key"}).status_code == 200
    response = client.get("/api/workspace")
    assert response.json()["ai_key_present"] is True
    assert "private-personal-key" not in response.text
    with database() as db:
        assert "private-personal-key" not in json.dumps(db.get(WorkspacePreferences, 1).data)
    assert response.json()["company_priority"] == "startups"


def test_unsafe_avatar_and_endpoint_inputs_are_rejected(client):
    assert client.put("/api/workspace", json={"avatar": "data:image/svg+xml;base64,abc"}).status_code == 422
    assert client.put("/api/workspace", json={"ai_base_url": "http://remote.example/v1"}).status_code == 422
    assert client.put("/api/workspace", json={"ai_base_url": "https://key:secret@example.com"}).status_code == 422
    assert client.put("/api/workspace", json={"automatic_enabled": True, "automatic_mode": "live"}).status_code == 422


def test_rules_prepare_filters_resume_without_altering_master(client):
    profile(client)
    before = client.get("/api/resume").json()
    result = client.post("/api/autopilot/run", json={"mode": "prepare", "job_id": 1})
    assert result.status_code == 200 and result.json()["created"] == 1
    row = client.get("/api/submissions").json()[0]
    assert row["status"] == "prepared"
    assert "Pottery" not in row["payload"]["resume"]["skills"]
    assert len(row["payload"]["resume"]["projects"]) == 1
    assert row["payload"]["resume"]["email"] == "alex@example.com"
    assert client.get("/api/resume").json() == before
    export = client.get(f"/api/submissions/{row['id']}/resume")
    assert export.status_code == 200 and "Pottery" not in export.text
    assert client.patch(f"/api/submissions/{row['id']}/tracking", json={"status": "rejected"}).status_code == 422


def test_personal_model_selects_existing_facts_and_uses_only_users_key(client, monkeypatch):
    profile(client)
    prefs(client, ai_provider="compatible", ai_base_url="http://localhost:11434/v1", ai_model="my-local-model")
    client.put("/api/workspace/credentials", json={"ai_key": "my-own-key"})
    seen = []

    def model(url, **kwargs):
        seen.append((url, kwargs))
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"skills": [0], "projects": [0], "experience": [0], "certifications": []})}}]}, request=httpx.Request("POST", url))

    monkeypatch.setattr("app.tailoring.httpx.post", model)
    response = client.post("/api/jobs/1/tailor", json={})
    assert response.status_code == 200, response.text
    assert response.json()["resume"]["skills"] == ["React"]
    assert response.json()["method"] == "personal_ai"
    assert seen[0][0] == "http://localhost:11434/v1/chat/completions"
    assert seen[0][1]["headers"]["Authorization"] == "Bearer my-own-key"
    sent_catalog = json.loads(seen[0][1]["json"]["messages"][1]["content"])
    assert "email" not in sent_catalog["catalog"]


def test_agent_indices_are_grounded_and_stale_context_is_rejected(client):
    profile(client)
    prefs(client, ai_provider="external_agent")
    task = client.get("/api/jobs/1/tailoring-context").json()
    plan = {"selection": {"skills": [0], "projects": [0]}, "context_hash": task["context_hash"]}
    assert client.post("/api/jobs/1/tailor", json=plan).status_code == 200
    assert client.post("/api/jobs/1/tailor", json={**plan, "selection": {"skills": [999]}}).status_code == 422
    assert client.post("/api/jobs/1/tailor", json={**plan, "selection": {"skills": [0, 0]}}).status_code == 422
    assert client.post("/api/jobs/1/tailor", json={**plan, "selection": {"skills": ["invented"]}}).status_code == 422
    profile(client, summary="Changed master resume")
    assert client.post("/api/jobs/1/tailor", json=plan).status_code == 422
    assert client.get("/api/agent/tasks").json()["tasks"]


def test_failed_model_does_not_submit_or_fall_back_to_someone_elses_model(client, monkeypatch):
    profile(client)
    prefs(client, ai_provider="compatible", ai_model="offline-model")

    def offline(*args, **kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr("app.tailoring.httpx.post", offline)
    client.post("/api/autopilot/run", json={"mode": "prepare", "job_id": 1})
    row = client.get("/api/submissions").json()[0]
    assert row["status"] == "tailoring_failed"
    assert client.get("/api/application-dashboard").json()[0]["status"] == "tailoring_failed"
    prefs(client, ai_provider="rules")
    assert client.post(f"/api/submissions/{row['id']}/prepare", json={}).status_code == 200
    assert client.get("/api/submissions").json()[0]["status"] == "prepared"


def test_confirmed_applications_get_real_tracking_and_only_filtered_resume_is_sent(client, monkeypatch):
    profile(client)
    prefs(client, connector_url="https://my-connector.example/apply")
    client.post("/api/autopilot/run", json={"mode": "prepare", "job_id": 1})
    seen = []

    def submit(url, **kwargs):
        seen.append(kwargs["json"])
        return httpx.Response(200, json={"submitted": True, "reference": "CONFIRMED-1"}, request=httpx.Request("POST", url))

    monkeypatch.setattr("app.autopilot.httpx.post", submit)
    client.post("/api/autopilot/run", json={"mode": "live", "job_id": 1})
    assert "source_resume" not in seen[0]
    assert "Pottery" not in seen[0]["resume"]["skills"]
    row = client.get("/api/application-dashboard").json()[0]
    assert row["status"] == "under_review" and row["reference"] == "CONFIRMED-1"
    assert client.patch(f"/api/submissions/{row['id']}/tracking", json={"status": "rejected", "notes": "Employer notified me."}).status_code == 200
    row = client.get("/api/application-dashboard").json()[0]
    assert row["status"] == "rejected" and len(row["events"]) == 2
    client.post("/api/autopilot/run", json={"mode": "live", "job_id": 1})
    assert len(seen) == 1


def test_company_priority_changes_real_application_order(client):
    profile(client)
    with database() as db:
        first, second = db.get(Job, 1), db.get(Job, 3)
        first.company = "Established Employer"
        second.title, second.description = first.title, first.description
        second.is_fictional = False
        second.company = "My Startup"
        db.commit()
    prefs(client, company_priority="startups", company_overrides={"My Startup": "startup", "Established Employer": "established"}, batch_limit=1)
    assert client.get("/api/jobs").json()[0]["company"] == "My Startup"
    client.post("/api/autopilot/run", json={"mode": "prepare"})
    assert client.get("/api/submissions").json()[0]["company"] == "My Startup"


def test_saved_automatic_preferences_drive_worker(client, monkeypatch):
    from app.job_worker import refresh_loop
    monkeypatch.setattr("app.workspace.ai_ready", lambda prefs: True)
    prefs(client, ai_provider="compatible", ai_model="local-model", automatic_enabled=True, automatic_mode="prepare")
    stop = Event()
    calls = []
    monkeypatch.setattr("app.job_worker.SessionLocal", database)
    monkeypatch.setattr("app.job_worker.sync_feeds", lambda db: None)

    def process(data, db):
        calls.append(data.mode)
        stop.set()

    monkeypatch.setattr("app.autopilot.process_applications", process)
    refresh_loop(stop)
    assert calls == ["prepare"]


def test_own_agent_can_record_actual_receipt_after_preparation(client):
    profile(client)
    client.post("/api/autopilot/run", json={"mode": "prepare", "job_id": 1})
    row = client.get("/api/submissions").json()[0]
    response = client.post(f"/api/submissions/{row['id']}/record-receipt", json={"submitted": True, "reference": "OWN-AGENT-RECEIPT"})
    assert response.status_code == 200 and response.json()["receipt_source"] == "personal_agent"
    assert client.get("/api/application-dashboard").json()[0]["status"] == "under_review"
    assert client.post(f"/api/submissions/{row['id']}/record-receipt", json={"submitted": True, "reference": "duplicate"}).status_code == 422


def test_verified_status_connector_updates_outcome(client, monkeypatch):
    from app.settings import settings
    profile(client)
    client.post("/api/autopilot/run", json={"mode": "prepare", "job_id": 1})
    row = client.get("/api/submissions").json()[0]
    client.post(f"/api/submissions/{row['id']}/record-receipt", json={"submitted": True, "reference": "ACTUAL-RECEIPT"})
    monkeypatch.setattr(settings, "submission_status_url", "https://my-ats.example/status")
    monkeypatch.setattr("app.application_tracking.httpx.post", lambda url, **kwargs: httpx.Response(200,
        json={"updates": [{"submission_id": row["id"], "status": "interview", "notes": "ATS invitation"}]}, request=httpx.Request("POST", url)))
    assert client.post("/api/submissions/sync-status").status_code == 200
    assert client.get("/api/application-dashboard").json()[0]["status"] == "interview"


def test_discovery_reports_servers_independently_and_never_sends_keys(client, monkeypatch):
    def inventory(url, **kwargs):
        assert "headers" not in kwargs
        assert kwargs["follow_redirects"] is False
        if "11434" in url:
            raise httpx.ConnectError("not running")
        return httpx.Response(200, json={"data": [{"id": "local-instruct"}, None, {"id": "local-instruct"}]}, request=httpx.Request("GET", url))
    monkeypatch.setattr("httpx.get", inventory)
    result = client.get("/api/workspace/ai-discovery").json()["services"]
    assert result[0]["available"] is False
    assert result[1]["models"] == ["local-instruct"]
    assert result[2]["name"] == "llama.cpp (GGUF)"
    assert result[2]["base_url"] == "http://127.0.0.1:8084/v1"
    assert result[2]["models"] == ["local-instruct"]


def test_claude_native_protocol_and_bound_credentials(client, monkeypatch):
    profile(client)
    prefs(client, ai_provider="compatible", ai_base_url="https://api.anthropic.com/v1", ai_model="user-claude-model")
    client.put("/api/workspace/credentials", json={"ai_key": "own-claude-key", "ai_base_url": "https://api.anthropic.com/v1"})
    def model(url, **kwargs):
        assert url == "https://api.anthropic.com/v1/messages"
        assert kwargs["headers"]["x-api-key"] == "own-claude-key"
        assert "Authorization" not in kwargs["headers"]
        assert kwargs["json"]["max_tokens"] > 0
        assert kwargs["json"]["system"]
        assert all(m["role"] != "system" for m in kwargs["json"]["messages"])
        return httpx.Response(200, json={"content": [{"type": "text", "text": json.dumps({"skills": [0], "projects": [], "experience": [], "certifications": []})}]}, request=httpx.Request("POST", url))
    monkeypatch.setattr("app.tailoring.httpx.post", model)
    assert client.post("/api/jobs/1/tailor", json={}).status_code == 200
    from app.workspace import personal_ai_key
    assert personal_ai_key("https://api.openai.com/v1") == ""


def test_discovery_handles_malformed_inventory(client, monkeypatch):
    monkeypatch.setattr("httpx.get", lambda url, **kwargs: httpx.Response(200, json={"models": None, "data": {}}, request=httpx.Request("GET", url)))
    assert all(not s["available"] for s in client.get("/api/workspace/ai-discovery").json()["services"])
