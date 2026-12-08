def setup_resume(client, **changes):
    data = {"name": "Alex Student", "email": "alex@example.com", "skills": ["React", "JavaScript"],
            "preferred_roles": ["Frontend Developer"], "minimum_score": 45,
            "projects": [{"name": "Portfolio", "description": "Built a React portfolio"}]}
    data.update(changes)
    response = client.put("/api/resume", json=data)
    assert response.status_code == 200
    return response.json()


def test_resume_round_trip_and_validation(client):
    saved = setup_resume(client)
    assert client.get("/api/resume").json() == saved
    assert client.put("/api/resume", json={"minimum_score": 101}).status_code == 422


def test_matching_and_preference_filters(client):
    setup_resume(client)
    matches = client.get("/api/matches").json()
    frontend = next(item for item in matches if item["job_id"] == 1)
    assert frontend["eligible"] is True
    assert frontend["score"] == 100
    setup_resume(client, locations=["Bengaluru"])
    assert not any(item["eligible"] for item in client.get("/api/matches").json())
    setup_resume(client, work_mode="Remote")
    assert not next(item for item in client.get("/api/matches").json() if item["job_id"] == 1)["eligible"]


def test_demo_snapshots_resume_and_skips_duplicates(client):
    setup_resume(client)
    assert client.post("/api/autopilot/run", json={"mode": "demo"}).json()["created"] == 1
    setup_resume(client, name="Changed Name")
    assert client.post("/api/autopilot/run", json={"mode": "demo"}).json()["created"] == 0
    rows = client.get("/api/submissions").json()
    assert len(rows) == 1
    assert rows[0]["status"] == "simulated"
    assert rows[0]["payload"]["resume"]["name"] == "Alex Student"
    # Simulation must not be misrepresented as a real application.
    assert client.get("/api/applications").json() == []


def test_missing_resume_and_live_connector_guard(client):
    assert client.post("/api/autopilot/run", json={"mode": "demo"}).status_code == 422
    setup_resume(client)
    assert client.post("/api/autopilot/run", json={"mode": "live"}).status_code == 422


def test_live_skips_fictional_jobs(client, monkeypatch):
    from app.settings import settings
    monkeypatch.setattr(settings, "submission_url", "https://connector.example/apply")
    setup_resume(client)
    assert client.post("/api/autopilot/run", json={"mode": "live"}).json()["created"] == 0


def test_live_confirmation_and_uncertain_result(client, monkeypatch):
    import httpx
    from app.database import get_db
    from app.main import app
    from app.models import Job
    from app.settings import settings
    setup_resume(client)
    with next(app.dependency_overrides[get_db]()) as db:
        job = db.get(Job, 1)
        job.is_fictional = False
        db.commit()
    monkeypatch.setattr(settings, "submission_url", "https://connector.example/apply")
    seen = []

    def confirm(url, **kwargs):
        seen.append(kwargs)
        return httpx.Response(200, json={"submitted": True, "reference": "ATS-123"}, request=httpx.Request("POST", url))

    monkeypatch.setattr("app.autopilot.httpx.post", confirm)
    assert client.post("/api/autopilot/run", json={"mode": "live"}).json()["created"] == 1
    assert client.get("/api/submissions").json()[0]["status"] == "submitted"
    assert seen[0]["headers"]["Idempotency-Key"].startswith("application-")


def test_live_unconfirmed_receipt_needs_review(client, monkeypatch):
    import httpx
    from app.database import get_db
    from app.main import app
    from app.models import Job
    from app.settings import settings
    setup_resume(client)
    with next(app.dependency_overrides[get_db]()) as db:
        db.get(Job, 1).is_fictional = False
        db.commit()
    monkeypatch.setattr(settings, "submission_url", "https://connector.example/apply")
    monkeypatch.setattr("app.autopilot.httpx.post", lambda url, **kw: httpx.Response(200, json={}, request=httpx.Request("POST", url)))
    client.post("/api/autopilot/run", json={"mode": "live"})
    assert client.get("/api/submissions").json()[0]["status"] == "needs_review"
    assert client.post("/api/autopilot/run", json={"mode": "live"}).json()["created"] == 0
