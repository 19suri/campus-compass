"""One private local workspace. Every cloned installation supplies its own AI."""
import base64
import hashlib
import time
from typing import Literal
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, SecretStr, field_validator
from sqlalchemy.orm import Session

from app.ai_connections import connection_kind, ai_headers
from app.database import get_db
from app.models import WorkspacePreferences
from app.settings import settings

router = APIRouter(prefix="/api/workspace", tags=["Personal workspace"])
# Session-only credentials never enter the database, API responses, or the repository.
runtime_credentials: dict[str, str] = {}
# Verification is process-local and expires. No keys or readiness flags are persisted.
ai_verification: dict[str, object] = {}


def connection_fingerprint(prefs):
    return hashlib.sha256(repr((prefs.ai_provider, prefs.ai_base_url, prefs.ai_model,
                               personal_ai_key(prefs.ai_base_url))).encode()).hexdigest()


def ai_ready(prefs):
    return ((prefs.ai_provider == "compatible" and bool(prefs.ai_model.strip())
             or prefs.ai_provider == "external_agent" and ai_verification.get("kind") == "external_agent")
            and ai_verification.get("fingerprint") == connection_fingerprint(prefs)
            and time.monotonic() < ai_verification.get("expires", 0))


def require_ai_ready(request: Request, db: Session = Depends(get_db)):
    if (not request.url.path.startswith("/api/") or request.url.path.startswith("/api/workspace")
            or request.url.path == "/api/health" or request.method == "OPTIONS"):
        return
    if not ai_ready(preferences(db)):
        raise HTTPException(428, "Test your model connection or connect your personal agent from Codex/Claude Code before using the application.")



def validate_endpoint(value: str) -> str:
    if not value:
        return value
    parsed = urlparse(value)
    local = parsed.hostname in ("localhost", "127.0.0.1", "::1")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Use a base URL without credentials, query parameters or fragments.")
    if not parsed.hostname or not (parsed.scheme == "https" or (parsed.scheme == "http" and local)):
        raise ValueError("Use HTTPS, or HTTP for a local loopback service.")
    return value.rstrip("/")


class Preferences(BaseModel):
    display_name: str = Field(default="", max_length=100)
    onboarded: bool = False
    guide_status: Literal["new", "skipped", "completed"] = "new"
    avatar: str = Field(default="", max_length=180000)
    avatar_color: Literal["forest", "indigo", "amber", "rose"] = "forest"
    company_priority: Literal["startups", "established", "both"] = "both"
    company_overrides: dict[str, Literal["startup", "established", "unknown"]] = Field(default_factory=dict, max_length=300)
    ai_provider: Literal["rules", "compatible", "external_agent"] = "rules"
    ai_base_url: str = Field(default="http://localhost:11434/v1", max_length=1000)
    ai_model: str = Field(default="", max_length=160)
    automatic_enabled: bool = False
    automatic_mode: Literal["prepare", "live"] = "prepare"
    batch_limit: int = Field(default=5, ge=1, le=20)
    connector_url: str = Field(default="", max_length=1000)
    career_goals: str = Field(default="", max_length=2000)

    @field_validator("ai_base_url", "connector_url")
    @classmethod
    def endpoint(cls, value):
        return validate_endpoint(value)

    @field_validator("avatar")
    @classmethod
    def valid_avatar(cls, value):
        if not value:
            return value
        header, separator, encoded = value.partition(",")
        if not separator or header not in ("data:image/png;base64", "data:image/jpeg;base64", "data:image/webp;base64"):
            raise ValueError("Upload a PNG, JPEG or WebP avatar.")
        try:
            raw = base64.b64decode(encoded, validate=True)
        except ValueError as error:
            raise ValueError("Invalid avatar encoding") from error
        valid = ((header.startswith("data:image/png") and raw.startswith(b"\x89PNG\r\n\x1a\n"))
                 or (header.startswith("data:image/jpeg") and raw.startswith(b"\xff\xd8\xff"))
                 or (header.startswith("data:image/webp") and raw.startswith(b"RIFF") and raw[8:12] == b"WEBP"))
        if not valid or len(raw) > 130000:
            raise ValueError("Avatar must be a valid image smaller than 130 KB.")
        return value


def preferences(db: Session) -> Preferences:
    row = db.get(WorkspacePreferences, 1)
    return Preferences.model_validate(row.data if row else {})


def personal_ai_key(base_url=None):
    bound = runtime_credentials.get("ai_base_url")
    if base_url is not None and bound and bound != base_url:
        return ""
    if "ai_key" in runtime_credentials:
        return runtime_credentials["ai_key"]
    return settings.personal_ai_key.get_secret_value()


def connector_config(db):
    return (preferences(db).connector_url or settings.submission_url,
            runtime_credentials.get("connector_token", "") or settings.submission_token)


def company_type(job, prefs):
    override = next((v for k, v in prefs.company_overrides.items() if k.casefold() == job.company.casefold()), None)
    if override:
        return override
    if job.company in ("Deloitte", "EY", "KPMG", "PwC"):
        return "established"
    evidence = (job.source_evidence or {}).get("company_type")
    return evidence if evidence in ("startup", "established") else "unknown"


def priority_rank(job, prefs):
    kind = company_type(job, prefs)
    preferred = "startup" if prefs.company_priority == "startups" else "established"
    if prefs.company_priority == "both":
        return 0
    return 0 if kind == preferred else 1 if kind == "unknown" else 2


@router.get("")
def read_workspace(db: Session = Depends(get_db)):
    prefs = preferences(db)
    return {**prefs.model_dump(), "ai_key_present": bool(personal_ai_key(prefs.ai_base_url)), "ai_ready": ai_ready(prefs),
            "connector_configured": bool(connector_config(db)[0]),
            "status_sync_configured": bool(settings.submission_status_url), "mode": "personal-local",
            "agent_client": ai_verification.get("client") if ai_ready(prefs) and prefs.ai_provider == "external_agent" else None}


@router.put("")
def save_workspace(data: Preferences, db: Session = Depends(get_db)):
    if data.ai_provider == "compatible":
        try:
            connection_kind(data.ai_base_url)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
    if data.automatic_enabled and not ai_ready(data):
        raise HTTPException(422, "Successfully test your AI connection before enabling automation.")
    if data.automatic_enabled and data.ai_provider == "external_agent":
        raise HTTPException(422, "External-agent mode is driven by your agent. Use its polling loop rather than the built-in automatic worker.")
    if data.automatic_enabled and data.ai_provider == "compatible" and not data.ai_model.strip():
        raise HTTPException(422, "Set your personal AI model before enabling automation.")
    if data.automatic_enabled and data.automatic_mode == "live" and not (data.connector_url or settings.submission_url):
        raise HTTPException(422, "Configure your submission connector before enabling live automation.")
    if connection_fingerprint(data) != connection_fingerprint(preferences(db)):
        ai_verification.clear()
    row = db.get(WorkspacePreferences, 1)
    if row is None:
        row = WorkspacePreferences(id=1)
        db.add(row)
    row.data = {**data.model_dump(), "guide_status": (row.data or {}).get("guide_status", "new")}
    db.commit()
    return read_workspace(db)


class GuideProgress(BaseModel):
    status: Literal["skipped", "completed"]


class AgentConnection(BaseModel):
    client: Literal["codex", "claude-code", "other"]


@router.post("/agent-connect")
def connect_agent(data: AgentConnection, db: Session = Depends(get_db)):
    """Explicit local client handshake, not provider authentication or inference verification."""
    prefs = preferences(db).model_copy(update={"ai_provider": "external_agent", "automatic_enabled": False})
    save_workspace(prefs, db)
    ai_verification.update(kind="external_agent", client=data.client,
                           fingerprint=connection_fingerprint(prefs), expires=time.monotonic() + 3600)
    return {"connected": True, "client": data.client, "ai_ready": True, "expires_in_seconds": 3600,
            "message": "Your agent supplies intelligence in its own session. This handshake does not verify its provider/model identity. No company submission occurred."}


@router.post("/agent-disconnect")
def disconnect_agent():
    ai_verification.clear()
    return {"connected": False}


@router.patch("/guide")
def save_guide_progress(data: GuideProgress, db: Session = Depends(get_db)):
    row = db.get(WorkspacePreferences, 1)
    if row is None:
        row = WorkspacePreferences(id=1, data=preferences(db).model_dump())
        db.add(row)
    row.data = {**row.data, "guide_status": data.status}
    db.commit()
    return read_workspace(db)


class Credentials(BaseModel):
    ai_base_url: str | None = Field(default=None, max_length=1000)
    ai_key: str | None = Field(default=None, max_length=4000)
    connector_token: str | None = Field(default=None, max_length=4000)


@router.put("/credentials")
def set_credentials(data: Credentials):
    if data.ai_key is not None and data.ai_key != personal_ai_key(data.ai_base_url):
        ai_verification.clear()
    for name, value in data.model_dump(exclude_none=True).items():
        if name != "ai_base_url" or data.ai_key is not None:
            runtime_credentials[name] = value
    return {"ok": True, "storage": "server memory until restart"}


@router.post("/ai-test")
def test_ai(db: Session = Depends(get_db)):
    from app.tailoring import ask_personal_ai
    ai_verification.clear()
    prefs = preferences(db)
    if prefs.ai_provider != "compatible":
        raise HTTPException(422, "Choose a personal compatible model to test its connection.")
    try:
        kind = connection_kind(prefs.ai_base_url)
        ai_headers(kind, personal_ai_key(prefs.ai_base_url))
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    fingerprint = connection_fingerprint(prefs)
    try:
        answer = ask_personal_ai(prefs, [{"role": "user", "content": 'Return only the JSON object {"ok":true}.'}])
        if answer.get("ok") is not True:
            raise ValueError("Your model did not return the expected JSON confirmation.")
    except ValueError as error:
        raise HTTPException(502, str(error)) from error
    # A settings/key change while the request was running must not verify the new connection.
    db.expire_all()
    if fingerprint != connection_fingerprint(preferences(db)):
        raise HTTPException(409, "AI settings changed during the test. Test the current connection again.")
    ai_verification.update(kind="compatible", fingerprint=fingerprint, expires=time.monotonic() + 3600)
    return {"ok": True, "model": prefs.ai_model, "ai_ready": True}


@router.get("/local-models")
def local_models():
    import httpx
    try:
        response = httpx.get("http://127.0.0.1:11434/api/tags", timeout=3)
        response.raise_for_status()
        names = [row["name"] for row in response.json()["models"] if isinstance(row.get("name"), str)]
        return {"available": True, "models": names}
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        return {"available": False, "models": [], "message": "Start Ollama locally with ollama serve and pull a model, then test the connection. No API key is required."}


@router.get("/ai-discovery")
def ai_discovery():
    """Probe fixed loopback services only; never transmit credentials or resume data."""
    import httpx
    from concurrent.futures import ThreadPoolExecutor

    def probe(service):
        name, base, path, collection, field = service
        try:
            response = httpx.get(base + path, timeout=2, follow_redirects=False)
            response.raise_for_status()
            rows = response.json()[collection]
            if not isinstance(rows, list):
                raise ValueError("Invalid model inventory")
            models = list(dict.fromkeys(row[field] for row in rows
                          if isinstance(row, dict) and isinstance(row.get(field), str) and row[field].strip()))
            return {"name": name, "base_url": base + "/v1", "available": True, "models": models}
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return {"name": name, "base_url": base + "/v1", "available": False, "models": []}

    services = [("Ollama", "http://127.0.0.1:11434", "/api/tags", "models", "name"),
                ("LM Studio", "http://127.0.0.1:1234", "/v1/models", "data", "id"),
                ("llama.cpp (GGUF)", "http://127.0.0.1:8084", "/v1/models", "data", "id")]
    with ThreadPoolExecutor(max_workers=3) as pool:
        detected = list(pool.map(probe, services))
    return {"services": detected, "message": "Detection checks running servers on this machine. A stopped or authenticated server may not be detected. Test a model to verify text and JSON support."}


class ModelLookup(BaseModel):
    ai_base_url: str = Field(max_length=1000)
    ai_key: SecretStr | None = None


@router.post("/ai-models")
def selected_models(data: ModelLookup | None = None, db: Session = Depends(get_db)):
    """List selected models without persisting supplied credentials or draft settings."""
    import httpx
    prefs = preferences(db)
    if data is None and prefs.ai_provider != "compatible":
        raise HTTPException(422, "Select a local model, OpenAI or Claude connection first.")
    try:
        base_url = (data.ai_base_url if data else prefs.ai_base_url).rstrip("/")
        kind = connection_kind(base_url)
        key = personal_ai_key(base_url) if base_url == prefs.ai_base_url else ""
        if data and data.ai_key is not None:
            key = data.ai_key.get_secret_value()
        headers = ai_headers(kind, key)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    try:
        response = httpx.get(base_url + "/models", headers=headers,
                             timeout=10, follow_redirects=False)
        response.raise_for_status()
        rows = response.json()["data"]
        if not isinstance(rows, list):
            raise ValueError("Invalid inventory")
        names = sorted({row["id"] for row in rows if isinstance(row, dict)
                        and isinstance(row.get("id"), str) and row["id"].strip()})
        return {"models": names, "connection": kind,
                "message": "Choose a text/chat model and test it. Listing a model does not verify inference support."}
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        status = f" (HTTP {error.response.status_code})" if isinstance(error, httpx.HTTPStatusError) else ""
        raise HTTPException(502, f"Could not list models{status}. Check that the server is running, your personal key is valid, and the endpoint supports /models. You can still enter a model ID manually.") from error
