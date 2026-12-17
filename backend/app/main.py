from contextlib import asynccontextmanager
from datetime import date, datetime, timezone
from typing import Annotated, Literal
from threading import Event, Thread

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.database import Base, engine, get_db, SessionLocal
from app.models import Application, Job, StudentProfile
from app.schemas import (
    ApplicationInput,
    ApplicationRead,
    JobRead,
    ProfileInput,
    ProfileRead,
    TrackedJobRead,
)
from app.settings import settings

DbSession = Annotated[Session, Depends(get_db)]
VALID_APPLICATION_STATUSES = ("saved", "applied", "interview", "offer", "rejected", "withdrawn")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.app_env != "development":
        raise RuntimeError(
            "This application currently supports single-user development mode only. "
            "Implement authentication and ownership checks before shared deployment."
        )
    worker = None
    stop = Event()
    if get_db not in app.dependency_overrides:
        Base.metadata.create_all(engine)
        from app.seed_data import seed_jobs
        with SessionLocal() as db:
            seed_jobs(db)
        if settings.background_refresh_enabled:
            from app.job_worker import refresh_loop
            worker = Thread(target=refresh_loop, args=(stop,), daemon=True, name="job-feed-refresh")
            worker.start()
    try:
        yield
    finally:
        stop.set()
        if worker:
            worker.join(timeout=1)
        from app.local_ai import stop_local
        stop_local()


from app.workspace import require_ai_ready

app = FastAPI(
    dependencies=[Depends(require_ai_ready)],
    title="Campus Compass API",
    description="Single-user local development API for the student job assistant.",
    version="1.1.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "PUT", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)

from app.autopilot import router as autopilot_router, resume_data
from app.student_rules import fits_stage, student_fit
from app.job_feeds import router as job_feeds_router, sync_feeds
from app.notifications import router as notifications_router
from app.career_sources import BIG_FOUR
from app.workspace import router as workspace_router, preferences, priority_rank, company_type
from app.tailoring import router as tailoring_router
from app.application_tracking import router as tracking_router
from app.agent_api import router as agent_router
app.include_router(autopilot_router)
app.include_router(job_feeds_router)
app.include_router(notifications_router)
app.include_router(workspace_router)
app.include_router(tailoring_router)
app.include_router(tracking_router)
app.include_router(agent_router)
from app.job_import import router as job_import_router
app.include_router(job_import_router)
from app.local_ai import router as device_ai_router
app.include_router(device_ai_router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "mode": "single-user-development"}


def get_or_create_profile(db: Session) -> StudentProfile:
    profile = db.get(StudentProfile, 1)
    if profile is None:
        profile = StudentProfile(id=1)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


@app.get("/api/profile", response_model=ProfileRead)
def read_profile(db: DbSession) -> StudentProfile:
    return get_or_create_profile(db)


@app.put("/api/profile", response_model=ProfileRead)
def update_profile(profile_data: ProfileInput, db: DbSession) -> StudentProfile:
    profile = get_or_create_profile(db)
    for field, value in profile_data.model_dump().items():
        setattr(profile, field, value)
    db.commit()
    db.refresh(profile)
    return profile


@app.get("/api/jobs", response_model=list[JobRead])
def list_jobs(
    db: DbSession,
    q: str = Query(default="", max_length=160),
    location: str = Query(default="", max_length=160),
    work_mode: str = Query(default="", max_length=32),
    employment_type: str = Query(default="", max_length=40),
    include_demo: bool = Query(default=False),
    audience: Literal["student", "all"] = "student",
    student_stage: Literal["third_year", "final_semester", "fresher"] | None = None,
    opportunity: Literal["all", "internship", "graduate", "fresher"] = "all",
    source: str = Query(default="", max_length=80),
) -> list[Job]:
    sync_feeds(db)
    statement = select(Job).where(Job.state != "closed", or_(Job.deadline.is_(None), Job.deadline >= date.today()))
    if not include_demo:
        statement = statement.where(Job.is_fictional.is_(False))
    if source == "big4":
        statement = statement.where(Job.company.in_(BIG_FOUR))
    elif source:
        statement = statement.where(Job.source == source)
    if q.strip():
        pattern = f"%{q.strip()}%"
        statement = statement.where(
            or_(Job.title.ilike(pattern), Job.company.ilike(pattern), Job.description.ilike(pattern))
        )
    if location.strip():
        statement = statement.where(Job.location.ilike(f"%{location.strip()}%"))
    if work_mode:
        statement = statement.where(Job.work_mode == work_mode)
    if employment_type:
        statement = statement.where(Job.employment_type == employment_type)
    jobs = list(db.scalars(statement.order_by(Job.fetched_at.desc(), Job.id.desc())).all())
    stage = student_stage or resume_data(db).student_stage
    if audience == "student":
        jobs = [job for job in jobs if fits_stage(job, stage)]
    if opportunity != "all":
        jobs = [job for job in jobs if student_fit(job)["category"] == opportunity]
    prefs = preferences(db)
    for job in jobs:
        job.company_type = company_type(job, prefs)
    jobs.sort(key=lambda job: priority_rank(job, prefs))
    return jobs


@app.get("/api/jobs/{job_id}", response_model=JobRead)
def read_job(job_id: int, db: DbSession) -> Job:
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    job.company_type = company_type(job, preferences(db))
    return job


@app.get("/api/applications", response_model=list[TrackedJobRead])
def list_applications(
    db: DbSession,
    status: str | None = Query(default=None),
) -> list[dict[str, Application | Job]]:
    statement = select(Application, Job).join(Job, Application.job_id == Job.id)
    if status is not None:
        if status not in VALID_APPLICATION_STATUSES:
            raise HTTPException(status_code=422, detail="Unknown application status")
        statement = statement.where(Application.status == status)
    rows = db.execute(statement.order_by(Application.updated_at.desc())).all()
    return [{"application": application, "job": job} for application, job in rows]


@app.post("/api/jobs/{job_id}/applications", response_model=ApplicationRead, status_code=201)
def save_job(job_id: int, application_data: ApplicationInput, db: DbSession) -> Application:
    if db.get(Job, job_id) is None:
        raise HTTPException(status_code=404, detail="Job not found")
    application = db.scalar(select(Application).where(Application.job_id == job_id))
    if application is None:
        application = Application(job_id=job_id, **application_data.model_dump())
        db.add(application)
    else:
        application.status = application_data.status
        application.notes = application_data.notes
    if application.status != "saved" and application.applied_at is None:
        application.applied_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(application)
    return application


@app.patch("/api/applications/{application_id}", response_model=ApplicationRead)
def update_application(
    application_id: int,
    application_data: ApplicationInput,
    db: DbSession,
) -> Application:
    application = db.get(Application, application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found")
    application.status = application_data.status
    application.notes = application_data.notes
    if application.status != "saved" and application.applied_at is None:
        application.applied_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(application)
    return application


@app.delete("/api/applications/{application_id}", status_code=204)
def delete_application(application_id: int, db: DbSession) -> Response:
    application = db.get(Application, application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found")
    db.delete(application)
    db.commit()
    return Response(status_code=204)
