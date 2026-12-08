"""Persistent local inbox for newly discovered student opportunities."""
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Job, JobNotification
from app.student_rules import fits_stage

router = APIRouter(prefix="/api/notifications", tags=["Opening notifications"])


def record_opening(db, job):
    from app.autopilot import resume_data
    if job.is_fictional or (job.deadline and job.deadline < date.today()) or not fits_stage(job, resume_data(db).student_stage):
        return
    db.flush()
    if db.scalar(select(JobNotification).where(JobNotification.job_id == job.id)) is None:
        db.add(JobNotification(job_id=job.id))


def visible_notifications(db):
    from app.autopilot import resume_data
    stage = resume_data(db).student_stage
    rows = db.execute(select(JobNotification, Job).join(Job, Job.id == JobNotification.job_id)
                      .where(Job.state != "closed", Job.is_fictional.is_(False),
                             or_(Job.deadline.is_(None), Job.deadline >= date.today()))
                      .order_by(JobNotification.id.desc())).all()
    return [(note, job) for note, job in rows if fits_stage(job, stage)]


@router.get("")
def inbox(db: Session = Depends(get_db), limit: int = Query(default=50, ge=1, le=500)):
    rows = visible_notifications(db)
    return {"unread_count": sum(note.read_at is None for note, _ in rows), "total_count": len(rows),
            "items": [{"id": note.id, "job_id": job.id, "title": job.title, "company": job.company,
                       "source": job.source, "location": job.location,
                       "created_at": note.created_at.replace(tzinfo=timezone.utc) if note.created_at.tzinfo is None else note.created_at,
                       "read": note.read_at is not None, "url": job.original_url} for note, job in rows[:limit]]}


@router.post("/read-all")
def read_all(db: Session = Depends(get_db)):
    for note, _ in visible_notifications(db):
        if note.read_at is None:
            note.read_at = datetime.now(timezone.utc)
    db.commit()
    return {"ok": True}


@router.patch("/{notification_id}/read")
def read_notification(notification_id: int, db: Session = Depends(get_db)):
    note = db.get(JobNotification, notification_id)
    if note is None:
        raise HTTPException(404, "Notification not found")
    note.read_at = datetime.now(timezone.utc)
    db.commit()
    return {"ok": True}
