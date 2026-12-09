"""The real setup gate is exercised here without model/network dependencies."""
import httpx

from app.main import app
from app.workspace import require_ai_ready


def gated(client):
    app.dependency_overrides.pop(require_ai_ready, None)
    return client


def configure(client, **changes):
    body = {"ai_provider": "compatible", "ai_model": "local-text", "ai_base_url": "http://localhost:11434/v1", **changes}
    assert client.put("/api/workspace", json=body).status_code == 200


def working_model(monkeypatch):
    monkeypatch.setattr("app.tailoring.httpx.post", lambda url, **kwargs: httpx.Response(200,
        json={"choices": [{"message": {"content": '{"ok":true}'}}]}, request=httpx.Request("POST", url)))


def test_skip_does_not_unlock_and_readiness_cannot_be_spoofed(client):
    gated(client)
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/workspace").status_code == 200
    client.patch("/api/workspace/guide", json={"status": "skipped"})
    client.put("/api/workspace", json={"onboarded": True, "ai_ready": True})
    assert client.get("/api/profile").status_code == 428
    assert client.post("/api/autopilot/run", json={"mode": "prepare"}).status_code == 428
    assert client.get("/api/workspace").json()["ai_ready"] is False
    assert client.post("/api/workspace/ai-test").status_code == 422


def test_success_unlocks_and_model_key_expiry_and_restart_invalidate(client, monkeypatch):
    from app.workspace import ai_verification
    gated(client)
    configure(client)
    working_model(monkeypatch)
    assert client.get("/api/profile").status_code == 428
    assert client.post("/api/workspace/ai-test").status_code == 200
    assert client.get("/api/profile").status_code == 200
    assert client.get("/api/workspace").json()["ai_ready"] is True
    configure(client, display_name="New name")
    assert client.get("/api/profile").status_code == 200
    configure(client, ai_model="another-model")
    assert client.get("/api/profile").status_code == 428
    client.post("/api/workspace/ai-test")
    client.put("/api/workspace/credentials", json={"ai_key": "new-key"})
    assert client.get("/api/profile").status_code == 428
    client.post("/api/workspace/ai-test")
    ai_verification["expires"] = 0
    assert client.get("/api/profile").status_code == 428
    client.post("/api/workspace/ai-test")
    ai_verification.clear()
    assert client.get("/api/profile").status_code == 428


def test_remote_needs_key_and_failed_retest_revokes_readiness(client, monkeypatch):
    gated(client)
    configure(client, ai_base_url="https://api.openai.com/v1")
    client.put("/api/workspace/credentials", json={"ai_key": ""})
    assert client.post("/api/workspace/ai-test").status_code == 422
    client.put("/api/workspace/credentials", json={"ai_key": "user-owned-test-key"})
    working_model(monkeypatch)
    assert client.post("/api/workspace/ai-test").status_code == 200
    def offline(*args, **kwargs):
        raise httpx.ConnectError("offline")
    monkeypatch.setattr("app.tailoring.httpx.post", offline)
    assert client.post("/api/workspace/ai-test").status_code == 502
    assert client.get("/api/profile").status_code == 428
    assert client.put("/api/workspace", json={"automatic_enabled": True}).status_code == 422


def test_unverified_worker_does_not_process_applications(client, monkeypatch):
    from threading import Event
    from app.job_worker import refresh_loop
    from test_personal_workspace import database
    from app.workspace import Preferences
    stop = Event()
    monkeypatch.setattr("app.job_worker.SessionLocal", database)
    monkeypatch.setattr("app.job_worker.sync_feeds", lambda db: None)
    monkeypatch.setattr("app.workspace.preferences", lambda db: Preferences(onboarded=True, automatic_enabled=True))
    monkeypatch.setattr(stop, "wait", lambda timeout: stop.set())
    calls = []
    monkeypatch.setattr("app.autopilot.process_applications", lambda *args: calls.append(args))
    refresh_loop(stop)
    assert calls == []
