"""Bounded local model discovery and explicitly requested llama.cpp processes."""
import atexit
import hashlib
import os
from pathlib import Path
import shutil
import socket
import struct
import subprocess
import threading
import time

import httpx
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.database import get_db

router = APIRouter(prefix="/api/workspace/device-ai", tags=["Local AI setup"])
_lock = threading.RLock()
_files = {}
_process = None
_model_name = ""
_started = 0
BASE = "http://127.0.0.1:8084/v1"
SKIP = {"node_modules", ".git", ".venv", "venv", "__pycache__", "Cache", "Code Cache"}
ARCHITECTURES = {"llama", "qwen2", "qwen3", "qwen3moe", "gemma", "gemma2", "gemma3", "phi3", "phi2", "mistral"}


def scan_roots():
    home = Path.home()
    roots = [home / "Desktop/AI Models", home / "Downloads/AI Models", home / ".lmstudio/models",
             home / ".cache/lm-studio/models", home / ".cache/huggingface/hub"]
    if os.environ.get("OneDrive"):
        roots.extend([Path(os.environ["OneDrive"]) / "Desktop/AI Models", Path(os.environ["OneDrive"]) / "Desktop"])
    if os.environ.get("LOCALAPPDATA"):
        roots.extend(Path(os.environ["LOCALAPPDATA"]) / p for p in ("CML/models", "CML/llm-runtimes", "lm-studio/models"))
    roots.extend([home / "Desktop", home / "Downloads"])
    return list(dict.fromkeys(p for p in roots if p.is_dir()))


def gguf_info(path):
    """Read only bounded GGUF metadata, never tensor weights or adjacent files."""
    size = path.stat().st_size
    with path.open("rb") as f:
        def read(n):
            if n < 0 or f.tell() + n > min(size, 8 * 1024 * 1024):
                raise ValueError("Incomplete or oversized GGUF metadata")
            data = f.read(n)
            if len(data) != n:
                raise ValueError("Incomplete GGUF")
            return data

        def number(fmt):
            return struct.unpack("<" + fmt, read(struct.calcsize(fmt)))[0]

        def string():
            return read(number("Q")).decode("utf-8", errors="replace")

        def value(kind, depth=0):
            sizes = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}
            if kind in sizes:
                read(sizes[kind])
            elif kind == 8:
                return string()
            elif kind == 9 and depth == 0:
                item, count = number("I"), number("Q")
                if count > 500000:
                    raise ValueError("Oversized metadata array")
                if item in sizes:
                    read(count * sizes[item])
                else:
                    for _ in range(count):
                        value(item, 1)
            else:
                raise ValueError("Unsupported metadata type")

        if read(4) != b"GGUF" or number("I") not in (2, 3):
            raise ValueError("Not a supported GGUF file")
        tensors, count = number("Q"), number("Q")
        if not 0 < tensors < 100000 or not 0 < count < 10000:
            raise ValueError("Invalid GGUF header")
        architecture, template = "", ""
        for _ in range(count):
            key = string()
            result = value(number("I"))
            if key == "general.architecture":
                architecture = result
            elif key == "tokenizer.chat_template":
                template = result
        if architecture not in ARCHITECTURES or not template:
            raise ValueError("Requires a supported text model with a chat template")
        if size < 1024 * 1024:
            raise ValueError("Model file is incomplete")
        if "-of-" in path.name:
            raise ValueError("Use a single-file GGUF rather than separate download shards")
        return architecture


def register(path, kind):
    path = path.resolve()
    stat = path.stat()
    signature = (stat.st_size, stat.st_mtime_ns)
    token = hashlib.sha256(str(path).encode()).hexdigest()[:24]
    _files[token] = (path, kind, signature)
    return token


@router.get("/scan")
def scan_device():
    roots = scan_roots()
    models, runtimes, notices, seen = [], [], [], set()
    count, deadline, limited = 0, time.monotonic() + 8, False
    with _lock:
        _files.clear()
        server = shutil.which("llama-server")
        if server:
            p = Path(server)
            runtimes.append({"id": register(p, "runtime"), "path": str(p), "name": p.name})
        for root in roots:
            for directory, folders, files in os.walk(root, followlinks=False):
                folders[:] = sorted(d for d in folders if d not in SKIP and not Path(directory, d).is_symlink()
                                    and not getattr(Path(directory, d), "is_junction", lambda: False)())
                if len(Path(directory).relative_to(root).parts) >= 9:
                    folders[:] = []
                count += len(files) + len(folders)
                if count > 40000 or time.monotonic() > deadline:
                    limited = True
                    break
                for name in files:
                    if time.monotonic() > deadline:
                        limited = True
                        break
                    if not name.lower().endswith(".gguf") and name.lower() not in ("llama-server.exe", "llama-server"):
                        continue
                    path = Path(directory, name)
                    if path.is_symlink() or path in seen:
                        continue
                    seen.add(path)
                    try:
                        if name.lower() in ("llama-server.exe", "llama-server"):
                            if str(path.resolve()) not in {r["path"] for r in runtimes}:
                                runtimes.append({"id": register(path, "runtime"), "path": str(path), "name": name})
                        elif name.lower().endswith(".gguf"):
                            architecture = gguf_info(path)
                            models.append({"id": register(path, "model"), "path": str(path), "name": name,
                                           "size_gb": round(path.stat().st_size / 1024**3, 2),
                                           "architecture": architecture, "state": "candidate"})
                    except (OSError, ValueError, struct.error) as error:
                        if name.lower().endswith(".gguf"):
                            notices.append(f"{name}: {error}")
                if limited:
                    break
            if limited:
                break
    return {"models": models[:100], "runtimes": runtimes[:30], "roots": [str(r) for r in roots],
            "limited": limited, "notices": notices[:20],
            "message": "Files are candidates until a real JSON connection test succeeds. Embedding models are not chat models."}


def checked_file(token, kind):
    entry = _files.get(token)
    if not entry or entry[1] != kind:
        raise HTTPException(422, "Scan again and choose a detected model and runtime.")
    path, _, signature = entry
    try:
        stat = path.stat()
        if path.is_symlink() or (stat.st_size, stat.st_mtime_ns) != signature:
            raise OSError()
    except OSError:
        raise HTTPException(409, "A selected file changed or disappeared. Scan again.")
    return path


class StartLocal(BaseModel):
    model_id: str
    runtime_id: str


@router.post("/start")
def start_local(data: StartLocal, db: Session = Depends(get_db)):
    global _process, _model_name, _started
    with _lock:
        if _process is not None and _process.poll() is None:
            raise HTTPException(409, "A model started by this app is already running. Stop it before switching.")
        model, runtime = checked_file(data.model_id, "model"), checked_file(data.runtime_id, "runtime")
        try:
            gguf_info(model)
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 8084))
        except (OSError, ValueError) as error:
            raise HTTPException(409, "Model unavailable or port 8084 is in use. Use an existing server or stop it first.") from error
        try:
            from app.workspace import ai_verification
            ai_verification.clear()
            _process = subprocess.Popen([str(runtime), "--model", str(model), "--host", "127.0.0.1",
                                         "--port", "8084", "--alias", "campus-local", "--ctx-size", "8192",
                                         "--threads", "4", "--n-gpu-layers", "0"],
                                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        except OSError as error:
            raise HTTPException(422, "Could not launch llama-server. Extract the complete trusted runtime with its libraries.") from error
        _model_name, _started = model.name, time.monotonic()
        from app.workspace import preferences, save_workspace
        prefs = preferences(db).model_copy(update={"ai_provider": "compatible", "ai_base_url": BASE,
                                                   "ai_model": "campus-local", "automatic_enabled": False})
        try:
            save_workspace(prefs, db)
        except Exception:
            stop_local()
            raise
        return {"state": "loading", "base_url": BASE, "model": "campus-local"}


@router.get("/status")
def local_status():
    with _lock:
        if _process is None:
            return {"state": "stopped"}
        if _process.poll() is not None:
            return {"state": "failed", "message": "The model server exited. Check runtime libraries, available memory and the model download."}
        try:
            response = httpx.get("http://127.0.0.1:8084/health", timeout=1, follow_redirects=False)
            ready = response.status_code == 200
        except httpx.HTTPError:
            ready = False
        return {"state": "running" if ready else "loading", "name": _model_name,
                "elapsed_seconds": round(time.monotonic() - _started), "base_url": BASE, "model": "campus-local"}


@router.post("/stop")
def stop_local():
    global _process
    with _lock:
        if _process is not None and _process.poll() is None:
            _process.terminate()
            try:
                _process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                _process.kill()
                _process.wait(timeout=3)
        _process = None
    # A stopped model must not leave the workspace marked as verified.
    from app.workspace import ai_verification
    ai_verification.clear()
    return {"state": "stopped"}


atexit.register(stop_local)
