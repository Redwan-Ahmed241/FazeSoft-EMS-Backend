"""
app/services/project_env_service.py — Business logic for per-project env content.
"""
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.project_env import ProjectEnv
from app.models.user import User
from app.schemas.project_env import ProjectEnvOut, ProjectEnvUpdate
from app.services.project_service import ProjectService


class ProjectEnvService:
    @staticmethod
    async def get_env(
        project_id: UUID,
        current_user: User,
        db: AsyncSession,
    ) -> ProjectEnvOut:
        await ProjectService.ensure_project_related(project_id, current_user, db)
        env = await db.get(ProjectEnv, project_id)
        if not env:
            return ProjectEnvOut(
                project_id=project_id,
                content="",
                updated_by=None,
                updated_at=datetime.now(timezone.utc),
            )
        return ProjectEnvOut.model_validate(env)

    @staticmethod
    async def upsert_env(
        project_id: UUID,
        payload: ProjectEnvUpdate,
        current_user: User,
        db: AsyncSession,
    ) -> ProjectEnvOut:
        await ProjectService.ensure_project_related(project_id, current_user, db)
        env = await db.get(ProjectEnv, project_id)
        if not env:
            env = ProjectEnv(
                project_id=project_id,
                content=payload.content,
                updated_by=current_user.id,
            )
            db.add(env)
        else:
            env.content = payload.content
            env.updated_by = current_user.id

        await db.commit()
        await db.refresh(env)
        return ProjectEnvOut.model_validate(env)
