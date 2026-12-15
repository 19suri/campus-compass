import struct
from types import SimpleNamespace

import httpx
import pytest

from app import local_ai


def make_gguf(path, architecture="qwen2", chat=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    def string(value):
        data = value.encode()
        return struct.pack("<Q", len(data)) + data
    metadata = {"general.architecture": architecture}
    if chat:
        metadata["tokenizer.chat_template"] = "{{ messages }}"
    data = b"GGUF" + struct.pack("<IQQ", 3, 1, len(metadata))
    for key, value in metadata.items():
        data += string(key) + struct.pack("<I", 8) + string(value)
    with path.open("wb") as f:
        f.write(data)
        f.truncate(1024 * 1024)
    return path


@pytest.fixture
def device(tmp_path, monkeypatch):
    monkeypatch.setattr(local_ai, "scan_roots", lambda: [tmp_path])
    monkeypatch.setattr(local_ai.shutil, "which", lambda _: None)
    monkeypatch.setattr(local_ai, "_files", {})
    monkeypatch.setattr(local_ai, "_process", None)
    return tmp_path


def test_scan_finds_chat_model_runtime_but_skips_dependencies_and_nonmodels(client, device):
    make_gguf(device / "AI Models" / "chat.gguf")
    make_gguf(device / "node_modules" / "hidden.gguf")
    make_gguf(device / "embeddings.gguf", architecture="bert", chat=False)
    (device / "incomplete.gguf").write_bytes(b"GGUF")
    (device / "resume.txt").write_text("This must never be read")
    (device / "llama-server.exe").touch()
    result = client.get("/api/workspace/device-ai/scan").json()
    assert [m["name"] for m in result["models"]] == ["chat.gguf"]
    assert result["models"][0]["state"] == "candidate"
    assert len(result["runtimes"]) == 1
    assert len(result["notices"]) == 2
    assert "This must never be read" not in str(result)


def test_empty_scan_and_gate_do_not_require_ai(client, device):
    from app.main import app
    from app.workspace import require_ai_ready
    app.dependency_overrides.pop(require_ai_ready, None)
    result = client.get("/api/workspace/device-ai/scan")
    assert result.status_code == 200
    assert result.json()["models"] == []
    assert client.get("/api/workspace/device-ai/status").json()["state"] == "stopped"
    assert client.post("/api/workspace/device-ai/start", json={"model_id": "C:/anything", "runtime_id": "cmd.exe"}).status_code == 422


def test_modified_model_is_rejected_before_launch(client, device, monkeypatch):
    model = make_gguf(device / "chat.gguf")
    (device / "llama-server.exe").touch()
    scan = client.get("/api/workspace/device-ai/scan").json()
    model.write_bytes(b"replaced")
    monkeypatch.setattr(local_ai.subprocess, "Popen", lambda *a, **kw: pytest.fail("Must not execute"))
    assert client.post("/api/workspace/device-ai/start", json={"model_id": scan["models"][0]["id"], "runtime_id": scan["runtimes"][0]["id"]}).status_code == 409


def test_explicit_start_binds_loopback_polls_and_stops_only_own_process(client, device, monkeypatch):
    from app.workspace import ai_verification
    make_gguf(device / "chat model.gguf")
    (device / "llama-server.exe").touch()
    scan = client.get("/api/workspace/device-ai/scan").json()
    calls = []
    class Process:
        stopped = False
        def poll(self): return 0 if self.stopped else None
        def terminate(self): self.stopped = True
        def wait(self, **kwargs): return 0
    process = Process()
    def launch(command, **kwargs):
        calls.append(command)
        assert command[command.index("--host") + 1] == "127.0.0.1"
        assert command[command.index("--n-gpu-layers") + 1] == "0"
        return process
    monkeypatch.setattr(local_ai.subprocess, "Popen", launch)
    # Do not depend on a real local port being free in deterministic tests.
    class Socket:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def bind(self, address): assert address == ("127.0.0.1", 8084)
    monkeypatch.setattr(local_ai, "socket", SimpleNamespace(socket=lambda *a: Socket()))
    body = {"model_id": scan["models"][0]["id"], "runtime_id": scan["runtimes"][0]["id"]}
    ai_verification["fingerprint"] = "previous-model"
    assert client.post("/api/workspace/device-ai/start", json=body).json()["state"] == "loading"
    assert ai_verification == {}
    prefs = client.get("/api/workspace").json()
    assert prefs["ai_model"] == "campus-local"
    assert prefs["automatic_enabled"] is False
    assert prefs["ai_ready"] is False
    assert client.post("/api/workspace/device-ai/start", json=body).status_code == 409
    monkeypatch.setattr(local_ai.httpx, "get", lambda *a, **kw: httpx.Response(200))
    assert client.get("/api/workspace/device-ai/status").json()["state"] == "running"
    assert client.post("/api/workspace/device-ai/stop").json()["state"] == "stopped"
    assert process.stopped
    assert len(calls) == 1


@pytest.mark.parametrize("architecture,chat", [("bert", True), ("qwen2", False)])
def test_embeddings_and_models_without_chat_template_are_not_candidates(tmp_path, architecture, chat):
    with pytest.raises(ValueError):
        local_ai.gguf_info(make_gguf(tmp_path / "model.gguf", architecture, chat))
