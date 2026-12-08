from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


ApplicationStatus = Literal["saved", "applied", "interview", "offer", "rejected", "withdrawn"]
RemotePreference = Literal["any", "remote", "hybrid", "on-site"]


class ProfileInput(BaseModel):
    degree: str = Field(default="", max_length=160)
    field_of_study: str = Field(default="", max_length=160)
    graduation_year: int | None = Field(default=None, ge=1900, le=2100)
    skills: list[str] = Field(default_factory=list, max_length=50)
    experience: str = Field(default="", max_length=10000)
    preferred_roles: list[str] = Field(default_factory=list, max_length=30)
    locations: list[str] = Field(default_factory=list, max_length=30)
    remote_preference: RemotePreference = "any"
    weekly_availability_hours: int | None = Field(default=None, ge=0, le=168)
    work_authorization: str | None = Field(default=None, max_length=2000)

    @field_validator("skills", "preferred_roles", "locations")
    @classmethod
    def clean_list_entries(cls, values: list[str]) -> list[str]:
        return [value.strip()[:160] for value in values if value.strip()]


class ProfileRead(ProfileInput):
    id: int
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class JobRead(BaseModel):
    id: int
    source: str
    external_id: str
    title: str
    company: str
    description: str
    location: str
    work_mode: str
    employment_type: str
    salary: str | None
    requirements: list[str]
    deadline: date | None
    original_url: str
    application_url: str
    state: str
    is_fictional: bool
    fetched_at: datetime
    student_fit: dict = Field(default_factory=dict)
    description_scope: str | None = None
    company_type: str = "unknown"

    model_config = ConfigDict(from_attributes=True)


class ApplicationInput(BaseModel):
    status: ApplicationStatus = "saved"
    notes: str = Field(default="", max_length=5000)


class ApplicationRead(BaseModel):
    id: int
    job_id: int
    status: ApplicationStatus
    notes: str
    applied_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TrackedJobRead(BaseModel):
    application: ApplicationRead
    job: JobRead
