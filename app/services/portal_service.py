"""
app/services/portal_service.py — jobs and job applications.
"""
from typing import List, Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.concurrency import ensure_unchanged
from app.models.portal import Job, JobApplication, PortalCandidate
from app.models.user import User
from app.schemas.portal import ApplicationCreate, ApplicationOut, JobCreate, JobUpdate


async def _get_or_404(db: AsyncSession, model, key, name: str, lock: bool = False):
    row = await db.get(model, key, with_for_update=True if lock else None)
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{name} not found.")
    return row


class PortalService:
    @staticmethod
    async def list_jobs(db: AsyncSession, active_only: bool) -> List[Job]:
        query = select(Job).order_by(Job.created_at.desc())
        if active_only:
            query = query.where(Job.status == "Active")
        return list((await db.execute(query)).scalars().all())

    @staticmethod
    async def create_job(db: AsyncSession, payload: JobCreate, user: User) -> Job:
        job = Job(**payload.model_dump(), created_by=user.id)
        db.add(job)
        await db.commit()
        await db.refresh(job)
        return job

    @staticmethod
    async def update_job(db: AsyncSession, job_id: int, payload: JobUpdate) -> Job:
        updates = payload.model_dump(exclude_unset=True, exclude_none=True)
        expected = updates.pop("expected", None)
        job = await _get_or_404(db, Job, job_id, "Job", lock=bool(expected))
        ensure_unchanged(job, updates, expected)
        for field, value in updates.items():
            setattr(job, field, value)
        await db.commit()
        await db.refresh(job)
        return job

    @staticmethod
    async def delete_job(db: AsyncSession, job_id: int) -> None:
        await db.delete(await _get_or_404(db, Job, job_id, "Job"))
        await db.commit()

    @staticmethod
    async def list_applications(
        db: AsyncSession, candidate_id: Optional[UUID]
    ) -> List[ApplicationOut]:
        """candidate_id=None returns everyone's (staff only, enforced by the router)."""
        query = (
            select(JobApplication, PortalCandidate, Job.title)
            .join(PortalCandidate, PortalCandidate.id == JobApplication.candidate_id)
            .outerjoin(Job, Job.id == JobApplication.job_id)
            .order_by(JobApplication.applied_at.desc())
        )
        if candidate_id is not None:
            query = query.where(JobApplication.candidate_id == candidate_id)
        return [
            ApplicationOut(
                id=a.id,
                candidate_id=c.id,
                candidate_name=c.full_name,
                candidate_email=c.email,
                candidate_phone=c.phone or "",
                candidate_location=c.location or "",
                candidate_skills=c.skills or "",
                job_id=a.job_id,
                job_title=title or "Unknown Position",
                resume_url=a.resume_url or "",
                application_status=a.application_status or "Applied",
                applied_at=a.applied_at,
            )
            for a, c, title in (await db.execute(query)).all()
        ]

    @staticmethod
    async def apply(db: AsyncSession, payload: ApplicationCreate, user: User) -> None:
        job = await _get_or_404(db, Job, payload.job_id, "Job")
        if job.status != "Active":
            raise HTTPException(status.HTTP_409_CONFLICT, "This job is closed.")

        # Lock the applicant's row so two quick clicks cannot both pass the check below.
        profile = (
            await db.execute(
                select(PortalCandidate).where(PortalCandidate.id == user.id).with_for_update()
            )
        ).scalar_one_or_none()
        if not profile:
            profile = PortalCandidate(id=user.id)
            db.add(profile)
        profile.full_name = user.full_name or user.email
        profile.email = user.email
        profile.phone = user.phone or ""
        profile.location = user.location or ""
        profile.skills = user.skills or ""
        try:
            await db.flush()
        except IntegrityError:
            await db.rollback()
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "Could not save your applicant profile. Please try again or contact HR.",
            )

        existing = await db.execute(
            select(func.count())
            .select_from(JobApplication)
            .where(JobApplication.candidate_id == user.id, JobApplication.job_id == job.id)
        )
        if existing.scalar_one():
            raise HTTPException(status.HTTP_409_CONFLICT, "You have already applied for this job.")

        db.add(JobApplication(candidate_id=user.id, job_id=job.id, resume_url=payload.resume_url))
        await db.execute(
            update(Job)
            .where(Job.id == job.id)
            .values(applicants=func.coalesce(Job.applicants, 0) + 1)
        )
        await db.commit()

    @staticmethod
    async def set_application_status(db: AsyncSession, application_id: int, value: str) -> None:
        application = await _get_or_404(db, JobApplication, application_id, "Application")
        application.application_status = value
        await db.commit()
