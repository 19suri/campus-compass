from types import SimpleNamespace

import pytest

from app.student_rules import fits_stage, student_fit


def job(title, description="Build software with Python.", employment_type="Full-time"):
    return SimpleNamespace(title=title, description=description, requirements=[], employment_type=employment_type)


@pytest.mark.parametrize("title", ["Senior Software Engineer", "Lead Developer", "Software Engineer II", "Engineering Manager", "Staff Engineer"])
def test_senior_roles_are_never_student_matches(title):
    assert not fits_stage(job(title, "We mentor graduate interns."), "final_semester")


@pytest.mark.parametrize("title,description", [
    ("Software Intern", "Requires 3 years of experience."),
    ("Junior Developer", "Minimum of 2 years of professional experience."),
    ("Graduate Engineer", "3+ years of software development experience required."),
    ("Junior Developer", "2–4 years experience required."),
])
def test_experience_requirement_overrides_beginner_title(title, description):
    assert not fits_stage(job(title, description), "final_semester")


def test_stage_distinguishes_internships_from_fresher_jobs():
    internship = job("Software Engineering Intern")
    fresher = job("Junior Backend Developer")
    graduate = job("Graduate Engineer Trainee")
    assert fits_stage(internship, "third_year")
    assert not fits_stage(fresher, "third_year")
    assert not fits_stage(graduate, "third_year")
    assert fits_stage(fresher, "final_semester")
    assert fits_stage(graduate, "final_semester")
    assert student_fit(graduate)["category"] == "graduate"


def test_degree_completion_and_enrollment_constraints():
    graduate = job("Graduate Software Engineer", "A bachelor's degree is required.")
    student = job("Working Student Software Developer")
    assert not fits_stage(graduate, "final_semester")
    assert fits_stage(graduate, "fresher")
    assert fits_stage(student, "third_year")
    assert not fits_stage(student, "fresher")
    assert fits_stage(job("Graduate Engineer", "Bachelor's degree required or final-year students may apply."), "final_semester")


def test_unknown_roles_and_non_technical_internships_stay_out():
    assert not fits_stage(job("Software Developer"), "final_semester")
    assert not fits_stage(job("Marketing Intern", "Join our software engineering company."), "third_year")
    assert not fits_stage(job("Commercial Founder Associate Intern"), "third_year")
    assert not fits_stage(job("Growth & Operations Intern", "Work with our software engineers. It is a great team."), "third_year")
    assert fits_stage(job("Electrical Engineering Intern"), "third_year")


def test_student_filter_api_and_resume_stage_persistence(client):
    # Sample 1 is an engineering internship; sample 5 is an experienced/unspecified support role.
    client.put("/api/resume", json={"student_stage": "third_year", "degree_program": "B.Tech",
                                  "branch": "CSE", "college": "Engineering College", "graduation_year": 2028, "cgpa": 8.2})
    saved = client.get("/api/resume").json()
    assert saved["student_stage"] == "third_year"
    assert saved["cgpa"] == 8.2
    jobs = client.get("/api/jobs?include_demo=true").json()
    assert jobs
    assert all(item["student_fit"]["category"] == "internship" for item in jobs)
    assert all(item["student_fit"]["relevant"] for item in jobs)
    assert not client.get("/api/jobs?include_demo=true&opportunity=graduate").json()
    assert len(client.get("/api/jobs?include_demo=true&audience=all").json()) == 10
    assert client.get("/api/jobs?student_stage=invalid").status_code == 422


def test_auto_apply_enforces_student_stage(client):
    from app.autopilot import ResumeInput, match_job
    from datetime import date
    candidate = job("Junior Python Developer")
    candidate.id = 99
    candidate.company = "Employer"
    candidate.location = "Remote"
    candidate.work_mode = "Remote"
    candidate.deadline = date(2099, 1, 1)
    candidate.state = "active"
    candidate.is_fictional = False
    resume = ResumeInput(student_stage="third_year", skills=["Python"], preferred_roles=["Python Developer"])
    assert not match_job(candidate, resume)["eligible"]
    resume.student_stage = "final_semester"
    assert match_job(candidate, resume)["eligible"]
