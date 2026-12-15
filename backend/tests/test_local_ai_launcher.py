import importlib.util
from pathlib import Path

import pytest


spec = importlib.util.spec_from_file_location(
    "local_ai_launcher", Path(__file__).resolve().parents[2] / "scripts/start_local_ai.py")
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)


def test_launcher_passes_paths_with_spaces_as_arguments_and_binds_loopback(tmp_path, monkeypatch):
    server = tmp_path / "runtime folder" / "llama-server.exe"
    server.parent.mkdir()
    server.touch()
    model = tmp_path / "my model.gguf"
    model.touch()
    calls = []
    monkeypatch.setattr(launcher.subprocess, "call", lambda cmd, **kw: calls.append((cmd, kw)) or 0)
    assert launcher.main(["--server", str(server), "--model", str(model)]) == 0
    command, options = calls[0]
    assert command[0] == str(server.resolve())
    assert command[command.index("--model") + 1] == str(model.resolve())
    assert command[command.index("--host") + 1] == "127.0.0.1"
    assert command[command.index("--n-gpu-layers") + 1] == "0"
    assert options == {"shell": False}


@pytest.mark.parametrize("extra", [["--port", "65536"], ["--port", "0"],
                                  ["--context-size", "0"], ["--gpu-layers", "-1"]])
def test_invalid_options_never_start_runtime(tmp_path, monkeypatch, extra):
    server = tmp_path / "llama-server.exe"
    server.touch()
    model = tmp_path / "model.gguf"
    model.touch()
    monkeypatch.setattr(launcher.subprocess, "call", lambda *a, **kw: pytest.fail("Invalid launch"))
    with pytest.raises(SystemExit) as error:
        launcher.main(["--server", str(server), "--model", str(model), *extra])
    assert error.value.code == 2
