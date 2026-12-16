"""Resume -> explainable matches -> durable, duplicate-safe application queue."""
import re
from datetime import date, datetime, timezone
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Application, Job, MasterResume, Submission
from app.settings import settings
from app.student_rules import fits_stage, student_fit
from app.workspace import preferences, priority_rank, company_type, connector_config
from app.tailoring import Selection, tailor_resume, resume_text
from app.resume_latex import resume_latex, latex_download

router = APIRouter(prefix="/api", tags=["Master resume & autopilot"])
Db = Annotated[Session, Depends(get_db)]


class Project(BaseModel):
    name: str = Field(max_length=200)
    description: str = Field(default="", max_length=4000)
    technologies: str = Field(default="", max_length=500)
    url: str = Field(default="", max_length=1000)


class ResumeInput(BaseModel):
    name: str = Field(default="", max_length=160)
    email: str = Field(default="", max_length=254)
    phone: str = Field(default="", max_length=60)
    portfolio: str = Field(default="", max_length=1000)
    summary: str = Field(default="", max_length=4000)
    education: str = Field(default="", max_length=6000)
    experience: str = Field(default="", max_length=15000)
    certifications: str = Field(default="", max_length=4000)
    skills: list[str] = Field(default_factory=list, max_length=100)
    projects: list[Project] = Field(default_factory=list, max_length=50)
    preferred_roles: list[str] = Field(default_factory=list, max_length=30)
    locations: list[str] = Field(default_factory=list, max_length=30)
    work_mode: Literal["Any", "Remote", "Hybrid", "On-site"] = "Any"
    minimum_score: int = Field(default=45, ge=1, le=100)
    degree_program: Literal["B.Tech", "B.E."] = "B.Tech"
    student_stage: Literal["third_year", "final_semester", "fresher"] = "final_semester"
    college: str = Field(default="", max_length=200)
    branch: str = Field(default="", max_length=160)
    graduation_year: int | None = Field(default=None, ge=2000, le=2100)
    cgpa: float | None = Field(default=None, ge=0, le=10)

    @field_validator("skills", "preferred_roles", "locations")
    @classmethod
    def clean_entries(cls, values: list[str]) -> list[str]:
        return list(dict.fromkeys(value.strip()[:160] for value in values if value.strip()))


class RunInput(BaseModel):
    mode: Literal["demo", "live", "prepare"] = "demo"
    job_id: int | None = None
    selection: Selection | None = None
    context_hash: str | None = None


def resume_data(db: Session) -> ResumeInput:
    record = db.get(MasterResume, 1)
    return ResumeInput.model_validate(record.data if record else {})


@router.get("/resume", response_model=ResumeInput)
def read_resume(db: Db):
    return resume_data(db)


@router.get("/resume/latex")
def export_master_latex(db: Db, format: Literal["tex", "zip"] = "tex"):
    return latex_download(resume_data(db).model_dump(), "master-resume", format)


@router.post("/resume/latex")
def export_draft_latex(data: ResumeInput, format: Literal["tex", "zip"] = "tex"):
    # Export the current editor content without silently changing the saved master.
    return latex_download(data.model_dump(), "master-resume", format)


@router.put("/resume", response_model=ResumeInput)
def save_resume(data: ResumeInput, db: Db):
    record = db.get(MasterResume, 1)
    if record is None:
        record = MasterResume(id=1)
        db.add(record)
    record.data = data.model_dump()
    db.commit()
    return data


def contains(text: str, phrase: str) -> bool:
    return bool(phrase.strip()) and bool(re.search(r"(?<!\w)" + re.escape(phrase.strip().lower()) + r"(?!\w)", text.lower()))


def match_job(job: Job, resume: ResumeInput) -> dict:
    text = " ".join([job.title, job.description, *job.requirements])
    skills = [skill for skill in resume.skills if contains(text, skill)]
    roles = [role for role in resume.preferred_roles if contains(job.title, role)]
    role_match = bool(roles)
    location_match = not resume.locations or any(contains(job.location, loc) for loc in resume.locations)
    mode_match = resume.work_mode in ("Any", job.work_mode)
    score = round(60 * len(skills) / max(len(resume.skills), 1)) + (40 if role_match else 0)
    expired = job.deadline is not None and job.deadline < date.today()
    student_match = fits_stage(job, resume.student_stage)
    eligible = student_match and role_match and location_match and mode_match and not expired and job.state != "closed" and score >= resume.minimum_score
    reasons = [f"{len(skills)} of {len(resume.skills)} skills found", "Preferred role matches" if role_match else "No preferred role match"]
    if not location_match:
        reasons.append("Outside preferred locations")
    if not mode_match:
        reasons.append("Work mode differs")
    if expired:
        reasons.append("Deadline passed")
    if job.state == "closed":
        reasons.append("Listing is closed")
    if not student_match:
        reasons.append("Outside your B.Tech study-stage rules")
    if score < resume.minimum_score:
        reasons.append("Below your saved minimum match score")
    return {"job_id": job.id, "title": job.title, "company": job.company,
            "location": job.location, "work_mode": job.work_mode, "score": score,
            "matched_skills": skills, "eligible": eligible, "reasons": reasons,
            "is_fictional": job.is_fictional, "student_fit": student_fit(job)}


@router.get("/matches")
def matches(db: Db):
    resume = resume_data(db)
    prefs = preferences(db)
    jobs = [job for job in db.scalars(select(Job).where(Job.state != "closed")).all() if fits_stage(job, resume.student_stage)]
    jobs.sort(key=lambda job: (priority_rank(job, prefs), -match_job(job, resume)["score"]))
    return [{**match_job(job, resume), "company_type": company_type(job, prefs)} for job in jobs]


@router.get("/submissions")
def submissions(db: Db):
    rows = db.execute(select(Submission, Job).join(Job, Job.id == Submission.job_id).order_by(Submission.id.desc())).all()
    return [{"id": row.id, "job_id": job.id, "title": job.title, "company": job.company,
             "status": row.status, "score": row.score, "message": row.message,
             "created_at": row.created_at, "payload": row.payload,
             "tracking": row.payload.get("tracking", {"status": "under_review" if row.status == "submitted" else row.status, "notes": "", "events": []}),
             "tailored_text": resume_text(row.payload["resume"]) if row.payload.get("resume") else "",
             "application_url": job.application_url} for row, job in rows]


@router.post("/autopilot/run")
def run_autopilot(data: RunInput, db: Db):
    return process_applications(data, db)


def process_applications(data: RunInput, db: Session):
    resume = resume_data(db)
    if not resume.name.strip() or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", resume.email) or not resume.skills or not resume.preferred_roles:
        raise HTTPException(422, "Save your name, a valid email, skills, and preferred roles before running.")
    prefs = preferences(db)
    url, token = connector_config(db)
    if data.mode == "live" and not url:
        raise HTTPException(422, "Configure your company submission connector in Workspace settings before live applications.")
    if data.selection is not None and data.job_id is None:
        raise HTTPException(422, "Your agent's selection must target one job_id.")
    jobs = list(db.scalars(select(Job)).all())
    if data.job_id is not None:
        jobs = [job for job in jobs if job.id == data.job_id]
        if not jobs:
            raise HTTPException(404, "Job not found")
    jobs.sort(key=lambda job: (priority_rank(job, prefs), -match_job(job, resume)["score"]))
    previously_applied = set(db.scalars(select(Application.job_id).where(Application.status != "saved")).all())
    created = 0
    outcomes = {"prepared": 0, "submitted": 0, "simulated": 0, "needs_review": 0, "tailoring_failed": 0}
    for job in jobs:
        if created >= prefs.batch_limit:
            break
        if job.id in previously_applied:
            continue
        match = match_job(job, resume)
        if data.job_id == job.id and not match["eligible"]:
            raise HTTPException(422, "This job does not meet your saved application rules: " + "; ".join(match["reasons"]))
        if not match["eligible"] or (data.mode in ("live", "prepare") and job.is_fictional) or (data.mode == "demo" and not job.is_fictional):
            continue
        existing = db.scalar(select(Submission).where(Submission.job_id == job.id))
        if existing:
            if data.mode == "live" and existing.status == "prepared":
                submit_prepared(existing, db)
                created += 1
                outcomes[existing.status] = outcomes.get(existing.status, 0) + 1
            continue
        payload = {"job": {"id": job.id, "external_id": job.external_id, "company": job.company,
                           "title": job.title, "application_url": job.application_url},
                   "source_resume": resume.model_dump(), "resume": resume.model_dump(),
                   "matched_skills": match["matched_skills"], "company_type": company_type(job, prefs)}
        row = Submission(job_id=job.id, score=match["score"], payload=payload, status="queued")
        db.add(row)
        # Persist before network I/O. A crash leaves a visible queued item, never a silent resubmission.
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            continue
        try:
            tailored = tailor_resume(resume, job, prefs, data.selection, data.context_hash)
            row.payload = {**payload, "resume": tailored["resume"], "tailoring": {key: value for key, value in tailored.items() if key != "resume"}}
            db.commit()
        except ValueError as error:
            row.status, row.message = "tailoring_failed", str(error)[:1000]
            db.commit()
            created += 1
            outcomes["tailoring_failed"] += 1
            continue
        if data.mode == "demo":
            row.status, row.message = "simulated", "Demo completed. No application was sent to a company."
        elif data.mode == "prepare":
            row.status, row.message = "prepared", "Job-specific resume prepared. No application has been sent."
        else:
            submit_prepared(row, db)
        db.commit()
        created += 1
        outcomes[row.status] = outcomes.get(row.status, 0) + 1
    return {"created": created, "mode": data.mode, "outcomes": outcomes}


def submit_prepared(row, db):
    url, token = connector_config(db)
    if not url:
        raise HTTPException(422, "No submission connector configured.")
    if row.status == "prepared":
        changed = db.execute(update(Submission).where(Submission.id == row.id, Submission.status == "prepared").values(status="queued"))
        if changed.rowcount != 1:
            db.rollback()
            raise HTTPException(409, "This prepared application is already being processed.")
    row.status = "queued"
    db.commit()
    # The full master snapshot remains local. Only the filtered resume goes to the company connector.
    outgoing = {key: row.payload[key] for key in ("job", "resume", "matched_skills")}
    outgoing["tailored_text"] = resume_text(row.payload["resume"])
    outgoing["tailored_latex"] = resume_latex(row.payload["resume"])
    outgoing["latex_compiler"] = "xelatex"
    headers = {"Idempotency-Key": f"application-{row.id}"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        response = httpx.post(url, json=outgoing,
                              headers=headers, timeout=30)
        response.raise_for_status()
        receipt = response.json()
        if not isinstance(receipt, dict) or receipt.get("submitted") is not True or not isinstance(receipt.get("reference"), str) or not receipt["reference"].strip():
            raise ValueError("Missing confirmed receipt")
        reference = receipt["reference"].strip()[:300]
        row.status, row.message = "submitted", f"Confirmed: {reference}"
        row.payload = {**row.payload, "reference": reference, "receipt_source": "connector",
                       "tracking": {"status": "under_review", "notes": "Submission confirmed by connector.",
                                    "events": [{"status": "under_review", "at": datetime.now(timezone.utc).isoformat(), "source": "connector"}]}}
    except (httpx.HTTPError, ValueError):
        row.status, row.message = "needs_review", "No confirmed receipt. Check connector records before retrying."
    db.commit()
