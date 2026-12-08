"""One private local workspace. Every cloned installation supplies its own AI."""
import base64
from typing import Literal
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import WorkspacePreferences
from app.settings import settings

router = APIRouter(prefix="/api/workspace", tags=["Personal workspace"])
# Session-only credentials never enter the database, API responses, or the repository.
runtime_credentials: dict[str, str] = {}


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


def personal_ai_key():
    return runtime_credentials.get("ai_key", "") or settings.personal_ai_key.get_secret_value()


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
    return {**prefs.model_dump(), "ai_key_present": bool(personal_ai_key()),
            "connector_configured": bool(connector_config(db)[0]),
            "status_sync_configured": bool(settings.submission_status_url), "mode": "personal-local"}


@router.put("")
def save_workspace(data: Preferences, db: Session = Depends(get_db)):
    if data.automatic_enabled and data.ai_provider == "external_agent":
        raise HTTPException(422, "External-agent mode is driven by your agent. Use its polling loop rather than the built-in automatic worker.")
    if data.automatic_enabled and data.ai_provider == "compatible" and not data.ai_model.strip():
        raise HTTPException(422, "Set your personal AI model before enabling automation.")
    if data.automatic_enabled and data.automatic_mode == "live" and not (data.connector_url or settings.submission_url):
        raise HTTPException(422, "Configure your submission connector before enabling live automation.")
    row = db.get(WorkspacePreferences, 1)
    if row is None:
        row = WorkspacePreferences(id=1)
        db.add(row)
    row.data = {**data.model_dump(), "guide_status": (row.data or {}).get("guide_status", "new")}
    db.commit()
    return read_workspace(db)


class GuideProgress(BaseModel):
    status: Literal["skipped", "completed"]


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
    ai_key: str | None = Field(default=None, max_length=4000)
    connector_token: str | None = Field(default=None, max_length=4000)


@router.put("/credentials")
def set_credentials(data: Credentials):
    for name, value in data.model_dump(exclude_none=True).items():
        runtime_credentials[name] = value
    return {"ok": True, "storage": "server memory until restart"}


@router.post("/ai-test")
def test_ai(db: Session = Depends(get_db)):
    from app.tailoring import ask_personal_ai
    prefs = preferences(db)
    if prefs.ai_provider != "compatible":
        raise HTTPException(422, "Choose a personal compatible model to test its connection.")
    try:
        answer = ask_personal_ai(prefs, [{"role": "user", "content": 'Return only the JSON object {"ok":true}.'}])
        if answer.get("ok") is not True:
            raise ValueError("Your model did not return the expected JSON confirmation.")
    except ValueError as error:
        raise HTTPException(502, str(error)) from error
    return {"ok": True, "model": prefs.ai_model}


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
