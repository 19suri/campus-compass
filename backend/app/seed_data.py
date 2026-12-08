from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Job


FICTIONAL_JOBS = [
    {
        "external_id": "fictional-001",
        "title": "Junior Frontend Developer Intern",
        "company": "Northstar Learning Labs",
        "description": "Build accessible learning dashboards with React and TypeScript. Pair with a mentor and ship small features.",
        "location": "Boston, MA",
        "work_mode": "Hybrid",
        "employment_type": "Internship",
        "salary": "$24/hour",
        "requirements": ["Currently pursuing a degree in computer science or a related field", "JavaScript fundamentals"],
        "application_url": "https://example.com/jobs/fictional-001/apply",
    },
    {
        "external_id": "fictional-002",
        "title": "Data Analyst Co-op",
        "company": "Cedar Metrics Studio",
        "description": "Help analyze product usage and prepare clear reports using SQL, spreadsheets, and Python.",
        "location": "Remote — US",
        "work_mode": "Remote",
        "employment_type": "Co-op",
        "salary": "$28/hour",
        "requirements": ["Comfort with SQL", "Able to work 20 hours per week"],
        "application_url": "https://example.com/jobs/fictional-002/apply",
    },
    {
        "external_id": "fictional-003",
        "title": "Software Engineering Intern",
        "company": "Orbit Orchard",
        "description": "Contribute Python services and automated tests to a small product engineering team.",
        "location": "Seattle, WA",
        "work_mode": "On-site",
        "employment_type": "Internship",
        "salary": "$32/hour",
        "requirements": ["Enrolled in a degree program", "Python experience"],
        "application_url": "https://example.com/jobs/fictional-003/apply",
    },
    {
        "external_id": "fictional-004",
        "title": "Product Design Intern",
        "company": "Paper Kite Software",
        "description": "Create wireframes, prototypes, and usability notes for a friendly student planning app.",
        "location": "Chicago, IL",
        "work_mode": "Hybrid",
        "employment_type": "Internship",
        "salary": "$25/hour",
        "requirements": ["Portfolio showing interface design work", "Figma familiarity"],
        "application_url": "https://example.com/jobs/fictional-004/apply",
    },
    {
        "external_id": "fictional-005",
        "title": "Cloud Support Associate",
        "company": "Lantern Cloud Works",
        "description": "Help customers troubleshoot cloud deployments and document practical solutions.",
        "location": "Austin, TX",
        "work_mode": "Remote",
        "employment_type": "Full-time",
        "salary": "$68,000–$82,000/year",
        "requirements": ["Clear written communication", "Interest in cloud technology"],
        "application_url": "https://example.com/jobs/fictional-005/apply",
    },
    {
        "external_id": "fictional-006",
        "title": "Cybersecurity Analyst Intern",
        "company": "Blue Fern Security",
        "description": "Support defensive security reviews, summarize findings, and learn incident response workflows.",
        "location": "Washington, DC",
        "work_mode": "On-site",
        "employment_type": "Internship",
        "salary": "$30/hour",
        "requirements": ["Currently pursuing a cybersecurity or computing degree", "Basic networking knowledge"],
        "application_url": "https://example.com/jobs/fictional-006/apply",
    },
    {
        "external_id": "fictional-007",
        "title": "QA Automation Intern",
        "company": "Maple Thread Apps",
        "description": "Write and maintain browser checks, investigate bugs, and work with developers on quality.",
        "location": "Denver, CO",
        "work_mode": "Hybrid",
        "employment_type": "Internship",
        "salary": "$23/hour",
        "requirements": ["Interest in software testing", "Basic programming experience"],
        "application_url": "https://example.com/jobs/fictional-007/apply",
    },
    {
        "external_id": "fictional-008",
        "title": "Machine Learning Research Assistant",
        "company": "Quiet Lake Research",
        "description": "Prepare datasets and run experiments for an applied natural-language research group.",
        "location": "Remote — US",
        "work_mode": "Remote",
        "employment_type": "Part-time",
        "salary": "$26/hour",
        "requirements": ["Python experience", "Coursework in statistics or machine learning"],
        "application_url": "https://example.com/jobs/fictional-008/apply",
    },
    {
        "external_id": "fictional-009",
        "title": "IT Help Desk Student Assistant",
        "company": "Harborview Community College",
        "description": "Provide patient first-line technical help to students and staff on campus.",
        "location": "Portland, OR",
        "work_mode": "On-site",
        "employment_type": "Part-time",
        "salary": "$21/hour",
        "requirements": ["Currently enrolled student", "Available for two weekday shifts"],
        "application_url": "https://example.com/jobs/fictional-009/apply",
    },
    {
        "external_id": "fictional-010",
        "title": "Business Intelligence Intern",
        "company": "Sunroom Commerce",
        "description": "Turn business questions into dashboards and concise data stories for team leads.",
        "location": "New York, NY",
        "work_mode": "Hybrid",
        "employment_type": "Internship",
        "salary": "$27/hour",
        "requirements": ["SQL fundamentals", "Interest in data visualization"],
        "application_url": "https://example.com/jobs/fictional-010/apply",
    },
]


def seed_jobs(session: Session) -> int:
    inserted = 0
    for listing in FICTIONAL_JOBS:
        existing = session.scalar(
            select(Job).where(Job.external_id == listing["external_id"])
        )
        if existing is not None:
            continue
        job_data = {
            **listing,
            "description": f"[FICTIONAL SAMPLE — NOT A REAL OPENING] {listing['description']}",
        }
        session.add(
            Job(
                **job_data,
                source="Fictional sample listing",
                deadline=date(2027, 6, 30),
                original_url=listing["application_url"].replace("/apply", ""),
                state="active",
                is_fictional=True,
                source_evidence={"notice": "Invented sample data for local development."},
            )
        )
        inserted += 1
    session.commit()
    return inserted
