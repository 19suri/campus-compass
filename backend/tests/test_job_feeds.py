from datetime import datetime, timezone

import httpx


def response_for(url, rows):
    key = "jobs" if "remotive" in url else "data"
    return httpx.Response(200, json={key: rows}, request=httpx.Request("GET", url))


def remotive_job(**changes):
    return {"id": 123, "title": "React Developer", "company_name": "Example Employer",
            "url": "https://remotive.com/remote-jobs/software-dev/react-123",
            "description": "<h3>Build products</h3><p>React &amp; TypeScript</p><script>bad()</script>",
            "candidate_required_location": "Worldwide", "tags": ["React"],
            "job_type": "full_time", **changes}


def enable_feeds(monkeypatch):
    from app.settings import settings
    monkeypatch.setattr(settings, "live_jobs_enabled", True)


def test_discovery_excludes_fixtures(client):
    assert client.get("/api/jobs?audience=all").json() == []
    assert len(client.get("/api/jobs?include_demo=true&audience=all").json()) == 10


def test_live_sync_normalizes_and_caches_without_duplicates(client, monkeypatch):
    enable_feeds(monkeypatch)
    calls = []

    def fetch(url, **kwargs):
        calls.append(url)
        rows = [remotive_job()] if "remotive" in url else [{
            "slug": "python-456", "title": "Python Developer", "company_name": "Second Employer",
            "url": "https://www.arbeitnow.com/jobs/python-456", "location": "Berlin",
            "description": "&lt;p&gt;Build APIs&lt;/p&gt;", "remote": False, "tags": ["Python"]}]
        return response_for(url, rows)

    monkeypatch.setattr("app.job_feeds.httpx.get", fetch)
    jobs = client.get("/api/jobs?audience=all").json()
    assert len(jobs) == 2
    assert all(not job["is_fictional"] for job in jobs)
    react = next(job for job in jobs if job["source"] == "Remotive")
    assert react["work_mode"] == "Remote"
    assert react["employment_type"] == "Full-time"
    assert "bad()" not in react["description"]
    assert "React & TypeScript" in react["description"]
    assert next(job for job in jobs if job["source"] == "Arbeitnow")["work_mode"] == "Not specified"
    assert client.get("/api/jobs?q=React&audience=all").json()[0]["id"] == react["id"]
    client.post("/api/job-feeds/refresh")
    assert len(calls) == 2  # Repeated browsing never bypasses the source refresh interval.
    assert all(source.get("last_success") for source in client.get("/api/job-feeds").json()["sources"])


def age_cache():
    from app.main import app
    from app.database import get_db
    from app.models import JobFeedState
    override = app.dependency_overrides[get_db]
    session_generator = override()
    db = next(session_generator)
    try:
        for source in ("Remotive", "Arbeitnow"):
            row = db.get(JobFeedState, source)
            row.data = {**row.data, "last_attempt": 0}
        db.commit()
    finally:
        session_generator.close()


def test_feed_failure_preserves_previous_results(client, monkeypatch):
    enable_feeds(monkeypatch)
    monkeypatch.setattr("app.job_feeds.httpx.get", lambda url, **kw: response_for(url, [remotive_job()] if "remotive" in url else []))
    jobs = client.get("/api/jobs?audience=all").json()
    assert len(jobs) == 1
    age_cache()

    def fail(url, **kw):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr("app.job_feeds.httpx.get", fail)
    assert client.get("/api/jobs?audience=all").json()[0]["id"] == jobs[0]["id"]
    assert all(source.get("error") for source in client.get("/api/job-feeds").json()["sources"])


def test_missing_jobs_leave_discovery_but_keep_tracker(client, monkeypatch):
    enable_feeds(monkeypatch)
    monkeypatch.setattr("app.job_feeds.httpx.get", lambda url, **kw: response_for(url, [remotive_job()] if "remotive" in url else []))
    job_id = client.get("/api/jobs?audience=all").json()[0]["id"]
    client.post(f"/api/jobs/{job_id}/applications", json={"status": "saved"})
    age_cache()
    monkeypatch.setattr("app.job_feeds.httpx.get", lambda url, **kw: response_for(url, [remotive_job(id=456)] if "remotive" in url else []))
    assert all(job["id"] != job_id for job in client.get("/api/jobs?audience=all").json())
    assert client.get("/api/applications").json()[0]["job"]["id"] == job_id


def test_normalization_rejects_untrusted_urls():
    import pytest
    from app.job_feeds import normalize
    with pytest.raises(ValueError):
        normalize("Remotive", remotive_job(url="javascript:alert(1)"), datetime.now(timezone.utc))
