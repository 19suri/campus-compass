from datetime import datetime, timezone
from threading import Event

import httpx

from app.career_sources import listing


def enable_career_source(monkeypatch):
    from app.settings import settings
    monkeypatch.setattr(settings, "live_jobs_enabled", True)
    monkeypatch.setattr(settings, "career_sources_enabled", True)
    monkeypatch.setattr("app.job_feeds.SOURCES", {"Internshala": "https://internshala.com/internships/"})


def make_listing(key, title="Software Engineering Intern", source="Internshala"):
    row = listing(source, key, title, source, "Currently pursuing engineering. Python and React skills.",
                  "Bengaluru, India", f"https://internshala.com/internship/detail/{key}", datetime.now(timezone.utc))
    row["employment_type"] = "Internship"
    return row


def expire_source_cache():
    from app.database import get_db
    from app.main import app
    from app.models import JobFeedState
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        state = db.get(JobFeedState, "Internshala")
        state.data = {**state.data, "last_attempt": 0}
        db.commit()
    finally:
        generator.close()


def test_new_openings_notify_once_and_reads_persist(client, monkeypatch):
    enable_career_source(monkeypatch)
    rows = [make_listing("new-1"), make_listing("senior-1", "Senior Software Engineer")]
    monkeypatch.setattr("app.job_feeds.download_career_source", lambda *args: rows)
    jobs = client.get("/api/jobs").json()
    assert len(jobs) == 1
    inbox = client.get("/api/notifications").json()
    assert inbox["unread_count"] == 1
    note = inbox["items"][0]
    assert note["job_id"] == jobs[0]["id"]
    assert client.patch(f"/api/notifications/{note['id']}/read").status_code == 200
    assert client.get("/api/notifications").json()["unread_count"] == 0
    expire_source_cache()
    client.post("/api/job-feeds/refresh")
    assert len(client.get("/api/notifications").json()["items"]) == 1
    rows.append(make_listing("new-2"))
    expire_source_cache()
    client.post("/api/job-feeds/refresh")
    inbox = client.get("/api/notifications").json()
    assert inbox["unread_count"] == 1
    assert len(inbox["items"]) == 2
    client.post("/api/notifications/read-all")
    assert client.get("/api/notifications").json()["unread_count"] == 0


def test_closed_openings_leave_inbox_and_tracker_remains(client, monkeypatch):
    enable_career_source(monkeypatch)
    rows = [make_listing("new-1")]
    monkeypatch.setattr("app.job_feeds.download_career_source", lambda *args: rows)
    job_id = client.get("/api/jobs").json()[0]["id"]
    client.post(f"/api/jobs/{job_id}/applications", json={"status": "saved"})
    rows.clear()
    expire_source_cache()
    client.post("/api/job-feeds/refresh")
    assert client.get("/api/notifications").json()["unread_count"] == 0
    assert client.get("/api/jobs").json() == []
    assert client.get("/api/applications").json()[0]["job"]["id"] == job_id


def test_source_failure_keeps_results_and_reports_unavailability(client, monkeypatch):
    enable_career_source(monkeypatch)
    monkeypatch.setattr("app.job_feeds.download_career_source", lambda *args: [make_listing("new-1")])
    assert client.get("/api/jobs").json()
    expire_source_cache()

    def blocked(*args):
        request = httpx.Request("GET", "https://internshala.com/internships/")
        response = httpx.Response(429, request=request, headers={"Retry-After": "7200"})
        response.raise_for_status()

    monkeypatch.setattr("app.job_feeds.download_career_source", blocked)
    assert client.get("/api/jobs").json()
    assert "429" in client.get("/api/job-feeds").json()["sources"][0]["error"]
    assert client.get("/api/notifications").json()["unread_count"] == 1
    expire_source_cache()
    monkeypatch.setattr("app.job_feeds.download_career_source", lambda *args: (_ for _ in ()).throw(AssertionError("Must respect Retry-After")))
    assert client.get("/api/jobs").json()


def test_expired_openings_do_not_notify(client, monkeypatch):
    from datetime import date
    enable_career_source(monkeypatch)
    row = make_listing("expired-1")
    row["deadline"] = date(2000, 1, 1)
    monkeypatch.setattr("app.job_feeds.download_career_source", lambda *args: [row])
    assert client.get("/api/jobs").json() == []
    assert client.get("/api/notifications").json()["unread_count"] == 0


def test_big_four_filter_excludes_other_employers(client, monkeypatch):
    enable_career_source(monkeypatch)
    monkeypatch.setattr("app.job_feeds.SOURCES", {"Internshala": "https://internshala.com", "Deloitte": "https://southasiacareers.deloitte.com"})
    monkeypatch.setattr("app.job_feeds.download_career_source", lambda source, now: [make_listing(source, source=source)])
    jobs = client.get("/api/jobs?source=big4").json()
    assert len(jobs) == 1
    assert jobs[0]["company"] == "Deloitte"
    assert all(job["source"] == "Internshala" for job in client.get("/api/jobs?source=Internshala").json())


def test_worker_refreshes_without_browsing(monkeypatch):
    from app.job_worker import refresh_loop
    stop = Event()
    calls = []

    class Session:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    def sync(db):
        calls.append(db)
        stop.set()

    monkeypatch.setattr("app.job_worker.SessionLocal", Session)
    monkeypatch.setattr("app.job_worker.sync_feeds", sync)
    refresh_loop(stop)
    assert len(calls) == 1
