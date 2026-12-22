"""
app/models/portal.py — career portal tables (already created by the Supabase SQL).

portal_candidates.password is deliberately not mapped: accounts live in auth.users.
"""
from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.core.database import Base


class Job(Base):
    __tablename__ = "jobs"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    title = Column(Text, nullable=False)
    department = Column(Text, default="")
    location = Column(Text, default="Remote")
    employment_type = Column(Text, default="Full-time")
    salary_range = Column(Text, default="Competitive")
    description = Column(Text, default="")
    requirements = Column(Text, default="")
    status = Column(String(20), default="Active")
    platforms = Column(JSONB, default=list)
    applicants = Column(Integer, default=0)
    views = Column(Integer, default=0)
    created_by = Column(UUID(as_uuid=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class PortalCandidate(Base):
    __tablename__ = "portal_candidates"

    id = Column(UUID(as_uuid=True), primary_key=True)  # same id as auth.users
    full_name = Column(Text, nullable=False)
    email = Column(Text, nullable=False)
    phone = Column(Text, default="")
    location = Column(Text, default="")
    skills = Column(Text, default="")


class JobApplication(Base):
    __tablename__ = "portal_job_applications"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    candidate_id = Column(UUID(as_uuid=True), ForeignKey("portal_candidates.id", ondelete="CASCADE"))
    job_id = Column(BigInteger, ForeignKey("jobs.id", ondelete="CASCADE"))
    resume_url = Column(Text, default="")
    application_status = Column(Text, default="Applied")
    applied_at = Column(DateTime(timezone=True), server_default=func.now())
