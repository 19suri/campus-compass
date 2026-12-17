"""Reproduce local performance numbers with synthetic data; no live services or personal DB.

Run: .venv/Scripts/python.exe scripts/benchmark.py
Timings include TestClient overhead, not a browser or network. AI inference is excluded.
"""
import json
import math
import os
import platform
from pathlib import Path
import statistics
import sys
from time import perf_counter

# Set these before importing the app: never connect the benchmark to workspace storage.
os.environ.update(DATABASE_URL="sqlite://", LIVE_JOBS_ENABLED="false",
                  CAREER_SOURCES_ENABLED="false", BACKGROUND_REFRESH_ENABLED="false",
                  SUBMISSION_URL="", SUBMISSION_STATUS_URL="")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Job
from app.autopilot import ResumeInput, match_job
from app.workspace import require_ai_ready


def measure(action, count=30, warmups=5):
    for _ in range(warmups):
        action()
    values = []
    for _ in range(count):
        start = perf_counter()
        action()
        values.append((perf_counter() - start) * 1000)
    ordered = sorted(values)
    return {"samples": count, "median_ms": round(statistics.median(values), 2),
            "p95_ms": round(ordered[math.ceil(.95 * count) - 1], 2)}


def main():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    Base.metadata.create_all(engine)
    def database():
        with sessions() as db:
            yield db
    app.dependency_overrides[get_db] = database
    app.dependency_overrides[require_ai_ready] = lambda: None
    resume = ResumeInput(name="Synthetic Candidate", email="synthetic@example.com",
                         skills=["React", "JavaScript", "TypeScript", "Python", "SQL", "Git", "HTML", "CSS", "Docker", "Linux"],
                         preferred_roles=["Frontend Developer"], minimum_score=45,
                         projects=[{"name": "Demo dashboard", "description": "React TypeScript frontend", "technologies": "React"},
                                   {"name": "Demo API", "description": "Python SQL API", "technologies": "Python"}],
                         experience="Built a React TypeScript dashboard.\n\nBuilt a Python SQL API.")
    jobs = [Job(external_id=f"benchmark:{i}", source="Synthetic benchmark", title="Frontend Developer Intern",
                company=f"Synthetic Company {i}", description="Currently pursuing B.Tech. React JavaScript TypeScript HTML CSS Git internship.",
                location="India", work_mode="Remote", employment_type="Internship", requirements=["React", "JavaScript"],
                original_url=f"https://example.com/jobs/{i}", application_url=f"https://example.com/jobs/{i}",
                state="active", is_fictional=False, source_evidence={}) for i in range(1000)]
    with sessions() as db:
        db.add_all(jobs)
        db.commit()
    try:
        with TestClient(app) as client:
            assert client.put("/api/resume", json=resume.model_dump()).status_code == 200
            def get(path):
                response = client.get(path)
                assert response.status_code == 200
                assert len(response.json()) == 1000
            next_job = iter(range(1, 36))
            def prepare():
                response = client.post("/api/autopilot/run", json={"mode": "prepare", "job_id": next(next_job)})
                assert response.status_code == 200, response.text
                assert response.json()["outcomes"]["prepared"] == 1
            results = {
                "environment": {"os": platform.system(), "python": platform.python_version(), "logical_cpus": os.cpu_count()},
                "dataset": {"jobs": 1000, "resume_skills": len(resume.skills), "resume_projects": len(resume.projects)},
                "method": "Single process, sequential requests, in-memory SQLite, 5 warmups then 30 samples; no AI/network/browser; setup gate bypassed.",
                "match_1000_jobs": measure(lambda: [match_job(job, resume) for job in jobs]),
                "GET_jobs_1000_results": measure(lambda: get("/api/jobs")),
                "GET_matches_1000_results": measure(lambda: get("/api/matches")),
                "POST_prepare_one_job_rules_only": measure(prepare),
            }
            print(json.dumps(results, indent=2))
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


if __name__ == "__main__":
    main()
