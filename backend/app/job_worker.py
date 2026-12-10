"""Run inside the local API process; source-specific caches enforce fetch limits."""
import logging
from threading import Event
import time

from app.database import SessionLocal
from app.job_feeds import sync_feeds

logger = logging.getLogger(__name__)


def refresh_loop(stop: Event):
    last_application_run = float("-inf")
    last_status_sync = float("-inf")
    while not stop.is_set():
        try:
            with SessionLocal() as db:
                sync_feeds(db)
                if stop.is_set():
                    break
                from app.workspace import preferences, ai_ready, test_ai
                from app.autopilot import RunInput, process_applications
                from app.application_tracking import sync_statuses
                from app.settings import settings
                prefs = preferences(db)
                now = time.monotonic()
                if prefs.automatic_enabled and prefs.onboarded and prefs.ai_provider == "compatible" and now - last_application_run >= 3600:
                    last_application_run = now
                    if not ai_ready(prefs):
                        test_ai(db)
                    process_applications(RunInput(mode=prefs.automatic_mode), db)
                if settings.submission_status_url and now - last_status_sync >= 3600:
                    last_status_sync = now
                    sync_statuses(db)
        except Exception:
            logger.exception("Background job refresh failed; the next check will retry.")
        stop.wait(60)
