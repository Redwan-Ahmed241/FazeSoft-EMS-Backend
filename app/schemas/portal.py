"""
app/schemas/portal.py — jobs and applications.
"""
from datetime import datetime
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

JobStatus = Literal["Active", "Archived"]
ApplicationStatus = Literal[
    "Applied", "Screened", "Interview", "Offer", "Hired", "Approved", "Rejected"
]


class JobCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    department: str = ""
    location: str = "Remote"
    employment_type: str = "Full-time"
    salary_range: str = "Competitive"
    description: str = ""
    requirements: str = ""
    status: JobStatus = "Active"
    platforms: List[str] = Field(default_factory=list)


class JobUpdate(BaseModel):
    # The values this edit started from; see services/concurrency.py.
    expected: Optional[dict] = None
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    department: Optional[str] = None
    location: Optional[str] = None
    employment_type: Optional[str] = None
    salary_range: Optional[str] = None
    description: Optional[str] = None
    requirements: Optional[str] = None
    status: Optional[JobStatus] = None
    platforms: Optional[List[str]] = None


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    department: Optional[str] = ""
    location: Optional[str] = ""
    employment_type: Optional[str] = ""
    salary_range: Optional[str] = ""
    description: Optional[str] = ""
    requirements: Optional[str] = ""
    status: Optional[str] = "Active"
    platforms: Optional[List[str]] = None
    applicants: Optional[int] = 0
    views: Optional[int] = 0
    created_at: Optional[datetime] = None


class ApplicationCreate(BaseModel):
    job_id: int
    resume_url: str = Field(default="", max_length=500)


class ApplicationStatusUpdate(BaseModel):
    application_status: ApplicationStatus


class ApplicationOut(BaseModel):
    id: int
    candidate_id: UUID
    candidate_name: str
    candidate_email: str
    candidate_phone: str
    candidate_location: str
    candidate_skills: str
    job_id: int
    job_title: str
    resume_url: str
    application_status: str
    applied_at: Optional[datetime] = None
