"""Import permitted real listings: python -m app.import_jobs path/to/jobs.json."""
import argparse
import json
from datetime import date
from pathlib import Path

from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy import select

from app.database import Base, engine, SessionLocal
from app.models import Job


class Listing(BaseModel):
    external_id: str = Field(min_length=1, max_length=120)
    title: str = Field(min_length=1, max_length=200)
    company: str = Field(min_length=1, max_length=160)
    description: str = Field(min_length=1)
    location: str = Field(min_length=1, max_length=160)
    work_mode: str = "Remote"
    employment_type: str = "Full-time"
    requirements: list[str] = Field(default_factory=list)
    salary: str | None = None
    deadline: date | None = None
    application_url: HttpUrl
    original_url: HttpUrl
    source: str = "User imported listing"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    records = json.loads(args.file.read_text(encoding="utf-8-sig"))
    if not isinstance(records, list):
        raise ValueError("File must contain a JSON array of job listings.")
    # Validate the entire file before any writes.
    listings = [Listing.model_validate(record) for record in records]
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        for listing in listings:
            existing = db.scalar(select(Job).where(Job.external_id == listing.external_id))
            if existing is not None and existing.is_fictional:
                raise ValueError("Cannot overwrite a fictional fixture. Use a distinct external_id.")
            values = listing.model_dump()
            values["application_url"] = str(listing.application_url)
            values["original_url"] = str(listing.original_url)
            if existing is None:
                db.add(Job(**values, is_fictional=False, state="active"))
            else:
                for key, value in values.items():
                    setattr(existing, key, value)
        db.commit()
    print(f"Imported or updated {len(listings)} real listing(s).")


if __name__ == "__main__":
    main()
