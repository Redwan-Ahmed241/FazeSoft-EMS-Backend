"""
app/api/v1/routers/portal_router.py — jobs (public read) and job applications.
"""
from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user, is_staff, require_staff
from app.core.database import get_db
from app.core.pagination import Page, page_params
from app.models.user import User
from app.schemas.portal import (
    ApplicationCreate,
    ApplicationOut,
    ApplicationStatusUpdate,
    JobCreate,
    JobOut,
    JobUpdate,
)
from app.services.portal_service import PortalService

jobs_router = APIRouter(prefix="/jobs", tags=["Jobs"])
applications_router = APIRouter(prefix="/applications", tags=["Applications"])


@jobs_router.get("/public", response_model=List[JobOut])
async def list_public_jobs(db: AsyncSession = Depends(get_db)):
    """Career page. No login; active jobs only."""
    return await PortalService.list_jobs(db, active_only=True)


@jobs_router.get("", response_model=List[JobOut])
async def list_all_jobs(user: User = Depends(require_staff), db: AsyncSession = Depends(get_db)):
    return await PortalService.list_jobs(db, active_only=False)


@jobs_router.post("", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def create_job(
    payload: JobCreate, user: User = Depends(require_staff), db: AsyncSession = Depends(get_db)
):
    return await PortalService.create_job(db, payload, user)


@jobs_router.patch("/{job_id}", response_model=JobOut)
async def update_job(
    job_id: int,
    payload: JobUpdate,
    user: User = Depends(require_staff),
    db: AsyncSession = Depends(get_db),
):
    return await PortalService.update_job(db, job_id, payload)


@jobs_router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job(
    job_id: int, user: User = Depends(require_staff), db: AsyncSession = Depends(get_db)
):
    await PortalService.delete_job(db, job_id)


@applications_router.get("", response_model=List[ApplicationOut])
async def list_applications(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    page: Page = Depends(page_params),
):
    """Staff see all; everyone else sees only their own."""
    return await PortalService.list_applications(db, None if is_staff(user) else user.id, page)


@applications_router.post("", status_code=status.HTTP_204_NO_CONTENT)
async def apply(
    payload: ApplicationCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await PortalService.apply(db, payload, user)


@applications_router.patch("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
async def update_application(
    application_id: int,
    payload: ApplicationStatusUpdate,
    user: User = Depends(require_staff),
    db: AsyncSession = Depends(get_db),
):
    await PortalService.set_application_status(db, application_id, payload.application_status)
