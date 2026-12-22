"""
app/api/v1/routers/project_env_router.py — Per-project env endpoints.
"""
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.project_env import ProjectEnvOut, ProjectEnvUpdate
from app.services.project_env_service import ProjectEnvService

router = APIRouter(
    prefix="/projects",
    tags=["Project Env"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/{project_id}/env", response_model=ProjectEnvOut)
async def get_project_env(
    project_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve the project's env content (restricted to users related to the project)."""
    return await ProjectEnvService.get_env(project_id, current_user, db)


@router.put("/{project_id}/env", response_model=ProjectEnvOut)
async def update_project_env(
    project_id: UUID,
    payload: ProjectEnvUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create or replace the project's env content (restricted to users related to the project)."""
    return await ProjectEnvService.upsert_env(project_id, payload, current_user, db)
