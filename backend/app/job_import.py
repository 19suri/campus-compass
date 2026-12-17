"""Import user-provided listing facts without fetching arbitrary URLs."""
import hashlib
import ipaddress
from datetime import datetime, timezone
from urllib.parse import urlparse, urlunparse
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Job
from app.job_feeds import plain_text
from app.notifications import record_opening
from app.schemas import JobRead

router = APIRouter(prefix="/api/job-imports", tags=["Import job listings"])


class JobImport(BaseModel):
    url: str = Field(max_length=2000)
    title: str = Field(min_length=1, max_length=200)
    company: str = Field(min_length=1, max_length=160)
    description: str = Field(min_length=30, max_length=50000)
    location: str = Field(default="Not specified", max_length=160)
    work_mode: Literal["Not specified", "Remote", "Hybrid", "On-site"] = "Not specified"
    employment_type: Literal["Not specified", "Internship", "Full-time", "Part-time", "Contract"] = "Not specified"

    @field_validator("title", "company", "description", "location")
    @classmethod
    def clean(cls, value):
        value = plain_text(value).strip()
        if not value:
            raise ValueError("Enter actual listing details")
        return value

    @field_validator("url")
    @classmethod
    def public_url(cls, value):
        parts = urlparse(value.strip())
        host = parts.hostname or ""
        if parts.scheme != "https" or "." not in host or parts.username or parts.password or parts.port not in (None, 443):
            raise ValueError("Use a public HTTPS job listing URL without credentials")
        try:
            ipaddress.ip_address(host)
        except ValueError:
            if host.endswith((".local", ".localhost", ".internal")):
                raise ValueError("Use a public job listing")
        else:
            raise ValueError("Use a public job site hostname")
        # Preserve query parameters: some employer sites identify jobs in the query.
        return urlunparse(parts._replace(netloc=host.lower(), fragment=""))


@router.post("", response_model=JobRead)
def import_job(data: JobImport, db: Session = Depends(get_db)):
    host = urlparse(data.url).hostname
    platforms = {"linkedin.com": "LinkedIn", "indeed.com": "Indeed", "internshala.com": "Internshala",
                 "ycombinator.com": "Y Combinator", "wellfound.com": "Wellfound", "naukri.com": "Naukri"}
    source = next((name for domain, name in platforms.items() if host == domain or host.endswith("." + domain)), "Imported listing")
    key = "import:" + hashlib.sha256(data.url.encode()).hexdigest()
    row = db.scalar(select(Job).where(Job.external_id == key))
    new = row is None
    values = dict(title=data.title, company=data.company, description=data.description, location=data.location,
                  original_url=data.url, application_url=data.url, source=source, external_id=key,
                  work_mode=data.work_mode, employment_type=data.employment_type, state="active", is_fictional=False,
                  fetched_at=datetime.now(timezone.utc), requirements=[],
                  source_evidence={"user_imported": True, "description_scope": "User-provided listing details; verify against the original employer page."})
    if new:
        row = Job(**values)
        db.add(row)
        record_opening(db, row)
    else:
        for key, value in values.items():
            setattr(row, key, value)
    db.commit()
    db.refresh(row)
    return row
