import httpx
import pytest

from app.ai_connections import connection_kind
from app.tailoring import ask_personal_ai
from app.workspace import Preferences


@pytest.mark.parametrize("url,kind", [
    ("http://localhost:11434/v1", "local"),
    ("http://127.0.0.1:1234/v1", "local"),
    ("http://[::1]:1235/v1", "local"),
    ("https://api.openai.com/v1/", "openai"),
    ("https://api.anthropic.com/v1", "claude"),
])
def test_supported_destinations(url, kind):
    assert connection_kind(url) == kind


@pytest.mark.parametrize("url", [
    "https://api.openai.com.evil.example/v1", "https://other.example/v1",
    "http://192.168.1.2:1234/v1", "https://api.openai.com:444/v1",
    "https://api.openai.com/v1?key=example", "https://api.openai.com/v1/other",
    "https://user:pass@api.anthropic.com/v1",
])
def test_unsupported_destinations_are_rejected_before_network(client, monkeypatch, url):
    def unexpected(*args, **kwargs):
        pytest.fail("An unsupported destination must never receive a request")
    monkeypatch.setattr("httpx.get", unexpected)
    monkeypatch.setattr("httpx.post", unexpected)
    assert client.post("/api/workspace/ai-models", json={"ai_base_url": url}).status_code == 422
    with pytest.raises(ValueError):
        ask_personal_ai(Preferences(ai_provider="compatible", ai_base_url=url, ai_model="text"), [])


@pytest.mark.parametrize("base,header", [
    ("http://127.0.0.1:1234/v1", "Authorization"),
    ("https://api.openai.com/v1", "Authorization"),
    ("https://api.anthropic.com/v1", "x-api-key"),
])
def test_model_listing_uses_matching_auth_without_saving_or_exposing_key(client, monkeypatch, base, header):
    before = client.get("/api/workspace").json()
    def inventory(url, **kwargs):
        assert url == base + "/models"
        assert kwargs["follow_redirects"] is False
        assert kwargs["headers"][header] == ("private-test-key" if header == "x-api-key" else "Bearer private-test-key")
        return httpx.Response(200, json={"data": [{"id": "text-model"}, None, {"id": "text-model"}]}, request=httpx.Request("GET", url))
    monkeypatch.setattr("httpx.get", inventory)
    response = client.post("/api/workspace/ai-models", json={"ai_base_url": base, "ai_key": "private-test-key"})
    assert response.status_code == 200
    assert response.json()["models"] == ["text-model"]
    assert "private-test-key" not in response.text
    assert client.get("/api/workspace").json() == before


def test_lm_studio_inference_uses_chat_and_json_format(client, monkeypatch):
    seen = []
    def chat(url, **kwargs):
        assert url == "http://127.0.0.1:1234/v1/chat/completions"
        assert kwargs["json"]["response_format"] == {"type": "json_object"}
        assert kwargs["json"]["stream"] is False
        seen.append(url)
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"ok":true}'}}]}, request=httpx.Request("POST", url))
    monkeypatch.setattr("httpx.post", chat)
    assert ask_personal_ai(Preferences(ai_model="local-instruct", ai_base_url="http://127.0.0.1:1234/v1"), [{"role": "user", "content": "Return JSON"}]) == {"ok": True}
    assert len(seen) == 1


def test_openai_uses_personal_key_and_disables_storage(client, monkeypatch):
    client.put("/api/workspace/credentials", json={"ai_base_url": "https://api.openai.com/v1", "ai_key": "personal-test-key"})
    def chat(url, **kwargs):
        assert url == "https://api.openai.com/v1/chat/completions"
        assert kwargs["headers"]["Authorization"] == "Bearer personal-test-key"
        assert kwargs["json"]["store"] is False
        assert kwargs["json"]["response_format"] == {"type": "json_object"}
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"ok":true}'}}]}, request=httpx.Request("POST", url))
    monkeypatch.setattr("httpx.post", chat)
    assert ask_personal_ai(Preferences(ai_model="account-text-model", ai_base_url="https://api.openai.com/v1"), [{"role": "user", "content": "Return JSON"}]) == {"ok": True}


def test_hourly_worker_rechecks_expired_connection_before_processing(client, monkeypatch):
    from threading import Event
    from app.job_worker import refresh_loop
    from test_personal_workspace import database
    stop = Event()
    calls = []
    monkeypatch.setattr("app.job_worker.SessionLocal", database)
    monkeypatch.setattr("app.job_worker.sync_feeds", lambda db: None)
    monkeypatch.setattr("app.workspace.preferences", lambda db: Preferences(onboarded=True, ai_provider="compatible", ai_model="local-instruct", automatic_enabled=True))
    monkeypatch.setattr("app.workspace.ai_ready", lambda prefs: False)
    monkeypatch.setattr("app.workspace.test_ai", lambda db: calls.append("verify"))
    def process(*args):
        calls.append("process")
        stop.set()
    monkeypatch.setattr("app.autopilot.process_applications", process)
    refresh_loop(stop)
    assert calls == ["verify", "process"]


def test_hourly_worker_never_processes_when_recheck_fails(client, monkeypatch):
    from threading import Event
    from fastapi import HTTPException
    from app.job_worker import refresh_loop
    from test_personal_workspace import database
    stop = Event()
    calls = []
    monkeypatch.setattr("app.job_worker.SessionLocal", database)
    monkeypatch.setattr("app.job_worker.sync_feeds", lambda db: None)
    monkeypatch.setattr("app.workspace.preferences", lambda db: Preferences(onboarded=True, ai_provider="compatible", ai_model="offline", automatic_enabled=True))
    monkeypatch.setattr("app.workspace.ai_ready", lambda prefs: False)
    def fail(db):
        raise HTTPException(502, "offline")
    monkeypatch.setattr("app.workspace.test_ai", fail)
    monkeypatch.setattr("app.autopilot.process_applications", lambda *args: calls.append("process"))
    monkeypatch.setattr(stop, "wait", lambda timeout: stop.set())
    refresh_loop(stop)
    assert calls == []
