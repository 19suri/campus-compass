"""One dashboard for prepared resumes, confirmed submissions and manual applications."""
from datetime import datetime, timezone
from typing import Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Application, Job, Submission
from app.settings import settings
from app.workspace import connector_config
from app.tailoring import TailorInput, tailor_resume, resume_text
from app.resume_latex import latex_download
from app.workspace import preferences

router = APIRouter(prefix="/api", tags=["Application lifecycle"])
Lifecycle = Literal["under_review", "interview", "offer", "rejected", "withdrawn"]


class TrackingUpdate(BaseModel):
    status: Lifecycle
    notes: str = Field(default="", max_length=4000)


class AgentReceipt(BaseModel):
    submitted: Literal[True]
    reference: str = Field(min_length=1, max_length=300)
    notes: str = Field(default="", max_length=2000)


@router.post("/submissions/{submission_id}/record-receipt")
def record_agent_receipt(submission_id: int, data: AgentReceipt, db: Session = Depends(get_db)):
    row = db.get(Submission, submission_id)
    if row is None:
        raise HTTPException(404, "Prepared application not found")
    if row.status != "prepared" or not data.reference.strip():
        raise HTTPException(422, "Only an unsent prepared application can receive your agent's submission receipt.")
    row.status, row.message = "submitted", "Submission reported by your personal agent. Verify the original source receipt."
    row.payload = {**row.payload, "reference": data.reference.strip(), "receipt_source": "personal_agent"}
    update_tracking(row, TrackingUpdate(status="under_review", notes=data.notes or row.message), "personal_agent")
    db.commit()
    return {"ok": True, "receipt_source": "personal_agent"}


def update_tracking(row, data, source="user"):
    prior = row.payload.get("tracking", {})
    now = datetime.now(timezone.utc).isoformat()
    row.payload = {**row.payload, "tracking": {"status": data.status, "notes": data.notes, "updated_at": now,
        "events": [*prior.get("events", []), {"status": data.status, "at": now, "source": source}][-100:]}}


@router.patch("/submissions/{submission_id}/tracking")
def track_submission(submission_id: int, data: TrackingUpdate, db: Session = Depends(get_db)):
    row = db.get(Submission, submission_id)
    if row is None:
        raise HTTPException(404, "Submission not found")
    if row.status != "submitted":
        raise HTTPException(422, "Only confirmed submissions can receive employer outcome statuses. Prepared and demo records have not been submitted.")
    update_tracking(row, data)
    db.commit()
    return row.payload["tracking"]


@router.get("/application-dashboard")
def dashboard(db: Session = Depends(get_db)):
    result = []
    for row, job in db.execute(select(Submission, Job).join(Job, Job.id == Submission.job_id)).all():
        tracking = row.payload.get("tracking", {})
        result.append({"id": row.id, "kind": "submission", "job_id": job.id, "title": job.title,
            "company": job.company, "location": job.location, "url": job.application_url,
            "status": tracking.get("status", "under_review") if row.status == "submitted" else row.status,
            "transport_status": row.status, "notes": tracking.get("notes", row.message),
            "events": tracking.get("events", []), "created_at": row.created_at.replace(tzinfo=timezone.utc),
            "reference": row.payload.get("reference"), "tailoring": row.payload.get("tailoring"),
            "tailored_resume": row.payload.get("resume"), "message": row.message})
    # Confirmed automated submissions already represent these jobs; avoid two dashboard entries.
    submitted_jobs = {row["job_id"] for row in result if row["transport_status"] == "submitted"}
    for row, job in db.execute(select(Application, Job).join(Job, Job.id == Application.job_id).where(Application.status != "saved")).all():
        if job.id in submitted_jobs:
            continue
        result.append({"id": row.id, "kind": "manual", "job_id": job.id, "title": job.title,
            "company": job.company, "location": job.location, "url": job.application_url,
            "status": "under_review" if row.status == "applied" else row.status,
            "transport_status": "manual", "notes": row.notes, "events": [],
            "created_at": row.created_at.replace(tzinfo=timezone.utc), "reference": None,
            "tailoring": None, "tailored_resume": None, "message": "Manually tracked by you."})
    return sorted(result, key=lambda item: item["created_at"], reverse=True)


@router.get("/submissions/{submission_id}/resume")
def download_resume(submission_id: int, db: Session = Depends(get_db), format: Literal["txt", "tex", "zip"] = "txt"):
    row = db.get(Submission, submission_id)
    if row is None:
        raise HTTPException(404, "Submission not found")
    if not row.payload.get("tailoring"):
        raise HTTPException(422, "This older record has no tailored resume. Prepare a new draft first.")
    if format in ("tex", "zip"):
        return latex_download(row.payload["resume"], f"tailored-resume-{row.id}", format)
    return Response(resume_text(row.payload["resume"]), media_type="text/plain; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="tailored-resume-{row.id}.txt"'})


@router.post("/submissions/{submission_id}/prepare")
def regenerate_draft(submission_id: int, data: TailorInput, db: Session = Depends(get_db)):
    from app.autopilot import resume_data
    row = db.get(Submission, submission_id)
    if row is None:
        raise HTTPException(404, "Submission not found")
    if row.status not in ("prepared", "tailoring_failed"):
        raise HTTPException(422, "Only an unsent draft or failed tailoring attempt can be regenerated.")
    resume, job = resume_data(db), db.get(Job, row.job_id)
    try:
        tailored = tailor_resume(resume, job, preferences(db), data.selection, data.context_hash)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    row.payload = {**row.payload, "source_resume": resume.model_dump(), "resume": tailored["resume"],
                   "tailoring": {key: value for key, value in tailored.items() if key != "resume"}}
    row.status, row.message = "prepared", "Tailored draft regenerated. Nothing has been submitted."
    db.commit()
    return {"ok": True}


@router.post("/submissions/sync-status")
def sync_statuses(db: Session = Depends(get_db)):
    if not settings.submission_status_url.startswith("https://"):
        raise HTTPException(422, "No HTTPS SUBMISSION_STATUS_URL configured. Update statuses yourself or connect your agent/ATS status adapter.")
    rows = list(db.scalars(select(Submission).where(Submission.status == "submitted")).all())
    rows = [row for row in rows if row.payload.get("reference")]
    if not rows:
        return {"updated": 0}
    _, token = connector_config(db)
    try:
        response = httpx.post(settings.submission_status_url,
            json={"applications": [{"submission_id": row.id, "reference": row.payload["reference"]} for row in rows]},
            headers={"Authorization": f"Bearer {token}"} if token else {}, timeout=30)
        response.raise_for_status()
        updates = response.json()["updates"]
        by_id = {row.id: row for row in rows}
        validated = []
        for item in updates:
            if item.get("submission_id") not in by_id:
                raise ValueError("Unknown submission")
            validated.append((by_id[item["submission_id"]], TrackingUpdate.model_validate(item)))
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise HTTPException(502, "Status connector failed or returned invalid updates. Existing statuses were retained.") from error
    for row, data in validated:
        if row.payload.get("tracking", {}).get("status") != data.status or row.payload.get("tracking", {}).get("notes") != data.notes:
            update_tracking(row, data, "status_connector")
    db.commit()
    return {"updated": len(validated)}
