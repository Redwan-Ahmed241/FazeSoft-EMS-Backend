"""
app/services/project_service.py — Business logic for project operations.
"""
from typing import List, Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.client import Client
from app.models.project import Project, ProjectStatus
from app.models.user import User
from app.schemas.project import ProjectCreate, ProjectUpdate


class ProjectService:
    @staticmethod
    async def create_project(
        db: AsyncSession,
        payload: ProjectCreate,
        current_user: User,
    ) -> Project:
        existing = await db.execute(
            select(Project).where(Project.project_code == payload.project_code)
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Project with code '{payload.project_code}' already exists.",
            )

        if not await db.get(Client, payload.client_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Client with id={payload.client_id} not found.",
            )

        manager_id = payload.manager_id or current_user.id
        if not await db.get(User, manager_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Manager with id={manager_id} not found.",
            )

        project = Project(
            project_name=payload.project_name,
            project_code=payload.project_code,
            description=payload.description,
            # A new project starts as "Planned"; it moves to "In Progress" once a
            # team is assigned to it (see TeamService.assign_team_to_project).
            status=ProjectStatus.Planned,
            manager_id=manager_id,
            client_id=payload.client_id,
            start_date=payload.start_date,
            end_date=payload.end_date,
        )
        db.add(project)
        await db.commit()
        await db.refresh(project)
        return project

    @staticmethod
    async def get_eligible_managers(db: AsyncSession) -> list[User]:
        """Return users with CTO or Head_of_Operations roles who are eligible to be project managers."""
        from app.models.role_permission import Role, UserRole
        result = await db.execute(
            select(User)
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .where(
                User.deleted_at.is_(None),
                User.banned_until.is_(None),
                (Role.name.in_(["CTO", "Head_of_Operations"])) |
                (Role.role_desc.in_(["Chief Technology Officer", "Head of Operations"]))
            )
            .distinct()
            .order_by(User.created_at.desc())
        )
        return list(result.scalars().all())

    @staticmethod
    async def ensure_project_related(
        project_id: UUID,
        current_user: User,
        db: AsyncSession,
    ) -> Project:
        """Verify project exists and current_user is CTO, manager, or a team member on it."""
        project = await db.get(Project, project_id)
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project with id={project_id} not found.",
            )

        if project.manager_id == current_user.id:
            return project

        from app.models.role_permission import Role, UserRole
        from app.models.team import ProjectTeam, TeamMember

        cto_res = await db.execute(
            select(Role.id)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(
                UserRole.user_id == current_user.id,
                (Role.name.ilike("CTO")) | (Role.role_desc.ilike("CTO")),
            )
        )
        if cto_res.scalars().first() is not None:
            return project

        member_res = await db.execute(
            select(TeamMember.user_id)
            .join(ProjectTeam, ProjectTeam.team_id == TeamMember.team_id)
            .where(
                ProjectTeam.project_id == project_id,
                TeamMember.user_id == current_user.id,
            )
        )
        if member_res.scalars().first() is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. Only users related to this project can perform this action.",
            )
        return project

    @staticmethod
    async def update_project(
        db: AsyncSession,
        project_id: UUID,
        payload: ProjectUpdate,
        current_user: Optional[User] = None,
    ) -> Project:
        _ = current_user
        result = await db.execute(
            select(Project).where(Project.project_id == project_id)
        )
        project = result.scalar_one_or_none()
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project with id={project_id} not found.",
            )

        # exclude_none: every editable column is NOT NULL
        updates = payload.model_dump(exclude_unset=True, exclude_none=True)
        code = updates.get("project_code")
        if code and code != project.project_code:
            clash = await db.execute(
                select(Project).where(
                    Project.project_code == code, Project.project_id != project_id
                )
            )
            if clash.scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Project with code '{code}' already exists.",
                )
        for field, value in updates.items():
            setattr(project, field, value)
        await db.commit()
        await db.refresh(project)
        return project

    @staticmethod
    async def get_all_projects(db: AsyncSession) -> List[Project]:
        result = await db.execute(
            select(Project).order_by(Project.created_at.desc())
        )
        return list(result.scalars().all())

    @staticmethod
    async def ensure_project_related(
        project_id: UUID,
        current_user: User,
        db: AsyncSession,
    ) -> Project:
        """Verify project exists and current_user is CTO, manager, or a team member on it."""
        project = await db.get(Project, project_id)
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project with id={project_id} not found.",
            )

        if project.manager_id == current_user.id:
            return project

        from app.models.role_permission import Role, UserRole
        from app.models.team import ProjectTeam, TeamMember

        cto_res = await db.execute(
            select(Role.id)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(
                UserRole.user_id == current_user.id,
                (Role.name.ilike("CTO")) | (Role.role_desc.ilike("CTO")),
            )
        )
        if cto_res.scalars().first() is not None:
            return project

        member_res = await db.execute(
            select(TeamMember.user_id)
            .join(ProjectTeam, ProjectTeam.team_id == TeamMember.team_id)
            .where(
                ProjectTeam.project_id == project_id,
                TeamMember.user_id == current_user.id,
            )
        )
        if member_res.scalars().first() is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. Only users related to this project can perform this action.",
            )
        return project

    @staticmethod
    async def get_my_projects(current_user: User, db: AsyncSession) -> List[Project]:
        """
        Returns projects where current user is:
        team member via team_member + project_teams tables OR manager_id === current_user.id
        """
        from app.models.team import ProjectTeam, TeamMember

        member_projects_subquery = (
            select(ProjectTeam.project_id)
            .join(TeamMember, TeamMember.team_id == ProjectTeam.team_id)
            .where(TeamMember.user_id == current_user.id)
        )

        result = await db.execute(
            select(Project)
            .where(
                (Project.manager_id == current_user.id)
                | (Project.project_id.in_(member_projects_subquery))
            )
            .order_by(Project.created_at.desc())
        )
        return list(result.scalars().all())

    @staticmethod
    async def ensure_project_related(
        project_id: UUID,
        current_user: User,
        db: AsyncSession,
    ) -> Project:
        """Verify project exists and current_user is CTO, manager, or a team member on it."""
        project = await db.get(Project, project_id)
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project with id={project_id} not found.",
            )

        if project.manager_id == current_user.id:
            return project

        from app.models.role_permission import Role, UserRole
        from app.models.team import ProjectTeam, TeamMember

        cto_res = await db.execute(
            select(Role.id)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(
                UserRole.user_id == current_user.id,
                (Role.name.ilike("CTO")) | (Role.role_desc.ilike("CTO")),
            )
        )
        if cto_res.scalars().first() is not None:
            return project

        member_res = await db.execute(
            select(TeamMember.user_id)
            .join(ProjectTeam, ProjectTeam.team_id == TeamMember.team_id)
            .where(
                ProjectTeam.project_id == project_id,
                TeamMember.user_id == current_user.id,
            )
        )
        if member_res.scalars().first() is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. Only users related to this project can perform this action.",
            )
        return project

    @staticmethod
    async def delete_project(
        db: AsyncSession,
        project_id: UUID,
    ) -> None:
        project = await db.get(Project, project_id)
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project with id={project_id} not found.",
            )

        # Remove project-team links first (DB-level cascade is unreliable here).
        from app.models.team import ProjectTeam

        await db.execute(
            ProjectTeam.__table__.delete().where(ProjectTeam.project_id == project_id)
        )

        await db.delete(project)
        await db.commit()

    @staticmethod
    async def get_project_by_id(db: AsyncSession, project_id: UUID) -> Project:
        result = await db.execute(
            select(Project).where(Project.project_id == project_id)
        )
        project = result.scalar_one_or_none()

        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project with id={project_id} not found.",
            )
        return project
