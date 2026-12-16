"""REST tool surface for the user's own agent, with no platform AI credentials."""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.autopilot import resume_data, match_job
from app.database import get_db
from app.models import Application, Job, Submission
from app.tailoring import context
from app.workspace import preferences, priority_rank, company_type

router = APIRouter(prefix="/api/agent", tags=["Bring your own agent"])


@router.get("/tasks")
def agent_tasks(db: Session = Depends(get_db)):
    resume, prefs = resume_data(db), preferences(db)
    processed = set(db.scalars(select(Submission.job_id)).all())
    processed.update(db.scalars(select(Application.job_id).where(Application.status != "saved")).all())
    jobs = [job for job in db.scalars(select(Job).where(Job.is_fictional.is_(False), Job.state != "closed")).all()
            if job.id not in processed and match_job(job, resume)["eligible"]]
    jobs.sort(key=lambda job: (priority_rank(job, prefs), -match_job(job, resume)["score"]))
    return {"instructions": "Use your own model to select catalog indices. Preview with POST /api/jobs/{id}/tailor; prepare or submit using POST /api/autopilot/run with job_id, selection and context_hash. Live mode needs your configured company connector.",
            "tasks": [{"job_id": job.id, "company": job.company, "company_type": company_type(job, prefs),
                       **context(resume, job)} for job in jobs[:prefs.batch_limit]]}
