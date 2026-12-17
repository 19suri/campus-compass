"""Fetch public feeds at most once per six hours; keep the last successful cache."""
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from html.parser import HTMLParser
from threading import Lock
from urllib.parse import urlparse
from xml.etree.ElementTree import ParseError

import httpx
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Job, JobFeedState
from app.settings import settings
from app.career_sources import CAREER_SOURCES, download_career_source
from app.notifications import record_opening

router = APIRouter(prefix="/api/job-feeds", tags=["Live job feeds"])
SOURCES = {
    "Remotive": "https://remotive.com/api/remote-jobs",
    "Arbeitnow": "https://www.arbeitnow.com/api/job-board-api",
}
SOURCES.update(CAREER_SOURCES)
SYNC_INTERVAL = 6 * 60 * 60
sync_lock = Lock()


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1
        if tag in ("p", "div", "li", "br", "h2", "h3", "h4"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def plain_text(value):
    parser = PlainText()
    parser.feed(unescape(str(value or "")))
    return "\n".join(line.strip() for line in "".join(parser.parts).splitlines() if line.strip())


def normalize(source, row, now):
    url = str(row.get("url", ""))
    host = urlparse(url).hostname or ""
    domain = "remotive.com" if source == "Remotive" else "arbeitnow.com"
    if urlparse(url).scheme != "https" or not (host == domain or host.endswith("." + domain)):
        raise ValueError("Invalid source listing URL")
    external = row.get("id") if source == "Remotive" else row.get("slug")
    if not external or not row.get("title") or not row.get("company_name"):
        raise ValueError("Missing required listing fields")
    kind = str(row.get("job_type", ""))
    job_types = {"full_time": "Full-time", "part_time": "Part-time", "contract": "Contract",
                 "internship": "Internship", "freelance": "Freelance"}
    if source == "Arbeitnow":
        kinds = row.get("job_types", [])
        kind = next((str(k).lower().replace("-", "_").replace(" ", "_") for k in kinds), "")
    return dict(external_id=f"{source.lower()}:{external}", source=source,
                title=plain_text(row["title"])[:200], company=plain_text(row["company_name"])[:160],
                description=plain_text(row.get("description"))[:50000],
                location=plain_text(row.get("candidate_required_location") if source == "Remotive" else row.get("location"))[:160] or "Not specified",
                work_mode="Remote" if source == "Remotive" or row.get("remote") is True else "Not specified",
                employment_type=job_types.get(kind, "Not specified"),
                salary=plain_text(row.get("salary"))[:120] or None,
                requirements=[plain_text(tag)[:160] for tag in row.get("tags", []) if isinstance(tag, str)][:50],
                deadline=None, original_url=url, application_url=url, state="active", is_fictional=False,
                fetched_at=now, source_evidence={"published_at": row.get("publication_date", row.get("created_at")),
                                               "feed_url": SOURCES[source]})


def sync_feeds(db: Session):
    if not settings.live_jobs_enabled:
        return
    if not sync_lock.acquire(blocking=False):
        return  # Discovery stays responsive while a background download is running.
    try:
        for source, url in SOURCES.items():
            if source in CAREER_SOURCES and not settings.career_sources_enabled:
                continue
            now = datetime.now(timezone.utc)
            state = db.get(JobFeedState, source)
            interval = 3600 if source in CAREER_SOURCES else SYNC_INTERVAL
            if state and (now.timestamp() - state.data.get("last_attempt", 0) < interval
                          or now.timestamp() < state.data.get("retry_after", 0)):
                continue
            if state is None:
                state = JobFeedState(source=source, data={})
                db.add(state)
            previous = dict(state.data)
            state.data = {**previous, "last_attempt": now.timestamp()}
            db.commit()
            try:
                if source in CAREER_SOURCES:
                    values = download_career_source(source, now)
                else:
                    response = httpx.get(url, timeout=20, follow_redirects=True,
                                         headers={"User-Agent": "CampusCompass/1.0 (local job discovery)"})
                    response.raise_for_status()
                    body = response.json()
                    rows = body.get("jobs" if source == "Remotive" else "data")
                    if not isinstance(rows, list) or not rows:
                        raise ValueError("Source returned an empty or invalid feed")
                    values = []
                    for row in rows:
                        try:
                            values.append(normalize(source, row, now))
                        except (ValueError, TypeError, AttributeError):
                            continue
                    if not values:
                        raise ValueError("Source returned no valid listings")
                existing = {job.external_id: job for job in db.scalars(select(Job).where(Job.source == source)).all()}
                seen = set()
                for value in values:
                    external_id = value["external_id"]
                    seen.add(external_id)
                    job = existing.get(external_id)
                    newly_available = job is None or job.state == "closed"
                    if job is None:
                        job = Job(**value)
                        db.add(job)
                        existing[external_id] = job
                    else:
                        for field, item in value.items():
                            setattr(job, field, item)
                    if newly_available:
                        record_opening(db, job)
                # These endpoints return a recent window, not a complete company directory.
                # Missing listings leave discovery without deleting tracked history.
                for external_id, job in existing.items():
                    if external_id not in seen and source != "Y Combinator" and not job.source_evidence.get("user_imported"):
                        job.state = "closed"
                state.data = {"last_attempt": now.timestamp(), "last_success": now.isoformat(),
                              "count": len(seen), "error": None}
                db.commit()
            except (httpx.HTTPError, ValueError, TypeError, AttributeError, ParseError) as error:
                db.rollback()
                state = db.get(JobFeedState, source)
                state.data = {**previous, "last_attempt": now.timestamp(),
                              "error": (f"Source returned HTTP {error.response.status_code}. " if isinstance(error, httpx.HTTPStatusError) else "Feed unavailable or layout changed. ")
                                       + "Showing the last successful download, if available."}
                if isinstance(error, httpx.HTTPStatusError):
                    retry = error.response.headers.get("Retry-After", "")
                    try:
                        next_attempt = now.timestamp() + int(retry) if retry.isdigit() else parsedate_to_datetime(retry).timestamp()
                        state.data = {**state.data, "retry_after": next_attempt}
                    except (ValueError, TypeError, OverflowError):
                        pass
                db.commit()
    finally:
        sync_lock.release()


@router.get("")
def feed_status(db: Session = Depends(get_db)):
    return {"sources": [{"name": source, "url": url,
                         "refresh_interval_hours": 1 if source in CAREER_SOURCES else 6,
                         **(db.get(JobFeedState, source).data if db.get(JobFeedState, source) else {})}
                        for source, url in SOURCES.items() if settings.career_sources_enabled or source not in CAREER_SOURCES],
            "refresh_interval_hours": 6, "background_refresh": settings.background_refresh_enabled and settings.live_jobs_enabled,
            "browser_poll_seconds": 60,
            "manual_sources": [
                {"name": "LinkedIn", "url": "https://www.linkedin.com/jobs/", "note": "Search on LinkedIn and import listing details; automatic scraping is not connected."},
                {"name": "Indeed", "url": "https://www.indeed.com/", "note": "Search on Indeed and import listing details; automatic scraping is not connected."},
                {"name": "Other platforms", "url": "https://www.wellfound.com/jobs", "note": "Import a job from any public HTTPS listing using its actual details."}
            ]}


@router.post("/refresh")
def refresh_feeds(db: Session = Depends(get_db)):
    sync_feeds(db)
    return feed_status(db)
