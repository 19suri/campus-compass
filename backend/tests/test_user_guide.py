import json

import httpx

from app.models import WorkspacePreferences
from test_personal_workspace import database, prefs, profile


def test_new_workspace_guide_can_be_skipped_and_completed(client):
    assert client.get("/api/workspace").json()["guide_status"] == "new"
    prefs(client, company_priority="startups", ai_provider="compatible", ai_model="my-model")
    skipped = client.patch("/api/workspace/guide", json={"status": "skipped"})
    assert skipped.status_code == 200
    assert skipped.json()["guide_status"] == "skipped"
    assert skipped.json()["company_priority"] == "startups"
    assert skipped.json()["ai_model"] == "my-model"
    assert skipped.json()["onboarded"] is True
    assert client.get("/api/workspace").json()["guide_status"] == "skipped"
    assert client.patch("/api/workspace/guide", json={"status": "completed"}).json()["guide_status"] == "completed"
    assert client.patch("/api/workspace/guide", json={"status": "invalid"}).status_code == 422


def test_saving_an_older_settings_draft_does_not_reset_guide_choice(client):
    original = prefs(client)
    assert original["guide_status"] == "new"
    client.patch("/api/workspace/guide", json={"status": "skipped"})
    original["ai_model"] = "changed-model"
    response = client.put("/api/workspace", json=original)
    assert response.status_code == 200
    assert response.json()["guide_status"] == "skipped"
    assert response.json()["ai_model"] == "changed-model"
    with database() as db:
        stored = db.get(WorkspacePreferences, 1).data
        assert stored["guide_status"] == "skipped"
        assert "ai_key" not in json.dumps(stored)


def test_guide_progress_can_be_recorded_without_completing_onboarding(client):
    response = client.patch("/api/workspace/guide", json={"status": "skipped"})
    assert response.status_code == 200
    assert response.json()["onboarded"] is False


def test_switching_model_keeps_master_and_existing_tailored_snapshot(client, monkeypatch):
    profile(client)
    original_resume = client.get("/api/resume").json()
    client.post("/api/autopilot/run", json={"mode": "prepare", "job_id": 1})
    original_attempt = client.get("/api/submissions").json()[0]
    prefs(client, ai_provider="compatible", ai_model="another-installed-model", ai_base_url="http://localhost:11434/v1")
    seen = []

    def model(url, **kwargs):
        seen.append(kwargs["json"]["model"])
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"skills": [0], "projects": [0], "experience": [], "certifications": []})}}]}, request=httpx.Request("POST", url))

    monkeypatch.setattr("app.tailoring.httpx.post", model)
    assert client.post("/api/jobs/1/tailor", json={}).status_code == 200
    assert seen == ["another-installed-model"]
    assert client.get("/api/resume").json() == original_resume
    assert client.get("/api/submissions").json()[0]["payload"] == original_attempt["payload"]
    assert client.post(f"/api/submissions/{original_attempt['id']}/prepare", json={}).status_code == 200
    assert client.get("/api/submissions").json()[0]["payload"]["resume"]["skills"] == ["React"]


def test_installed_model_refresh_reads_current_ollama_inventory(client, monkeypatch):
    models = [{"name": "first-model"}]

    def inventory(url, **kwargs):
        assert url == "http://127.0.0.1:11434/api/tags"
        return httpx.Response(200, json={"models": models}, request=httpx.Request("GET", url))

    monkeypatch.setattr("httpx.get", inventory)
    assert client.get("/api/workspace/local-models").json()["models"] == ["first-model"]
    models.append({"name": "new-model"})
    assert client.get("/api/workspace/local-models").json()["models"] == ["first-model", "new-model"]
