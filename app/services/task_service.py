import asyncio
import logging
from typing import List, Optional
from uuid import UUID

from fastapi import BackgroundTasks, HTTPException, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import Page
from app.models.notification import Notification
from app.models.project import Project
from app.models.task import Task, TaskAssignee, TaskPriority, TaskStatus
from app.models.team import ProjectTeam, TeamMember
from app.models.user import User
from app.schemas.task import TaskCreate, TaskOut, TaskUpdate
from app.services.email_service import EmailService
from app.services.project_service import ProjectService

logger = logging.getLogger("hiremate.tasks")


async def _validate_project_team(
    project_id: UUID,
    team_id: UUID,
    db: AsyncSession,
) -> None:
    """Verify team_id is assigned to project_id."""
    link_res = await db.execute(
        select(ProjectTeam.team_id).where(
            ProjectTeam.project_id == project_id,
            ProjectTeam.team_id == team_id,
        )
    )
    if link_res.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Team {team_id} is not assigned to project {project_id}.",
        )


async def _validate_project_members(
    project_id: UUID,
    user_ids: List[UUID],
    db: AsyncSession,
    team_id: Optional[UUID] = None,
) -> List[UUID]:
    """Deduplicate user_ids and verify every user belongs to the target team (or any team on the project)."""
    unique_ids = list(dict.fromkeys(user_ids))
    if not unique_ids:
        return []

    member_stmt = (
        select(TeamMember.user_id)
        .join(ProjectTeam, ProjectTeam.team_id == TeamMember.team_id)
        .where(
            ProjectTeam.project_id == project_id,
            TeamMember.user_id.in_(unique_ids),
        )
    )
    if team_id is not None:
        member_stmt = member_stmt.where(TeamMember.team_id == team_id)

    member_result = await db.execute(member_stmt)
    valid_ids = set(member_result.scalars().all())
    missing = [str(uid) for uid in unique_ids if uid not in valid_ids]
    if missing:
        scope = f"team {team_id} in project {project_id}" if team_id else f"any team assigned to project {project_id}"
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"User(s) {', '.join(missing)} are not members of {scope}.",
        )
    return unique_ids


def _add_assignment_notifications(
    user_ids: List[UUID],
    task_title: str,
    project_name: str,
    assigner_name: str,
    db: AsyncSession,
) -> None:
    """Queue in-app notifications for newly assigned users."""
    for uid in user_ids:
        db.add(
            Notification(
                user_id=uid,
                title=f"New Task Assigned: {task_title}",
                message=f"You have been assigned task '{task_title}' in project '{project_name}' by {assigner_name}.",
                type="task",
                is_read=False,
            )
        )


async def _dispatch_assignment_emails(
    user_ids: List[UUID],
    task: Task,
    project_name: str,
    assigner_name: str,
    db: AsyncSession,
    background_tasks: Optional[BackgroundTasks],
) -> None:
    """Send assignment emails to each newly assigned user."""
    if not user_ids:
        return
    try:
        res = await db.execute(select(User).where(User.id.in_(user_ids)))
        priority_val = task.priority.value if hasattr(task.priority, "value") else str(task.priority)
        deadline_val = str(task.deadline)

        for assignee in res.scalars().all():
            if not assignee.email:
                continue
            assignee_name = assignee.full_name or assignee.email.split("@")[0]
            kwargs = {
                "recipient_email": assignee.email,
                "recipient_name": assignee_name,
                "task_title": task.title,
                "task_description": task.description,
                "project_name": project_name,
                "priority": priority_val,
                "deadline": deadline_val,
                "assigned_by_name": assigner_name,
                "task_id": str(task.task_id),
                "project_id": str(task.project_id),
            }
            if background_tasks is not None:
                background_tasks.add_task(EmailService.send_task_assignment_email, **kwargs)
            else:
                asyncio.create_task(EmailService.send_task_assignment_email(**kwargs))
    except Exception as e:
        logger.warning("Failed to trigger assignment email for task %s: %s", task.task_id, e)


class TaskService:
    @staticmethod
    async def create_task(
        project_id: UUID,
        data: TaskCreate,
        current_user: User,
        db: AsyncSession,
        background_tasks: Optional[BackgroundTasks] = None,
    ) -> TaskOut:
        """Create a new task within a project and assign it to one or more team members."""
        project = await ProjectService.ensure_project_related(project_id, current_user, db)

        if data.team_id is not None:
            await _validate_project_team(project_id, data.team_id, db)

        assignee_ids = await _validate_project_members(
            project_id, data.assigned_to or [], db, team_id=data.team_id
        )
        task_priority = data.priority if data.priority is not None else TaskPriority.Medium

        task = Task(
            title=data.title,
            description=data.description,
            status=TaskStatus.Todo,
            priority=task_priority,
            project_id=project_id,
            team_id=data.team_id,
            assigned_by=current_user.id,
            deadline=data.deadline,
        )
        db.add(task)
        await db.flush()

        for uid in assignee_ids:
            db.add(TaskAssignee(task_id=task.task_id, user_id=uid))

        assigner_name = current_user.full_name or (
            current_user.email.split("@")[0] if current_user.email else "A team lead"
        )
        _add_assignment_notifications(assignee_ids, data.title, project.project_name, assigner_name, db)

        await db.commit()
        await db.refresh(task, ["assignees"])

        await _dispatch_assignment_emails(
            assignee_ids, task, project.project_name, assigner_name, db, background_tasks
        )
        return TaskOut.model_validate(task)

    @staticmethod
    async def get_all_tasks(
        project_id: UUID,
        db: AsyncSession,
        team_id: Optional[UUID] = None,
        page: Page = Page(),
    ) -> List[TaskOut]:
        """Fetch all tasks for a project (optionally filtered by team_id) ordered by created_at descending."""
        project = await db.get(Project, project_id)
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project with id={project_id} not found.",
            )

        stmt = select(Task).where(Task.project_id == project_id)
        if team_id is not None:
            stmt = stmt.where(Task.team_id == team_id)
        result = await db.execute(page.apply(stmt.order_by(Task.created_at.desc(), Task.task_id)))
        return [TaskOut.model_validate(t) for t in result.scalars().all()]

    @staticmethod
    async def get_tasks_for_user(user_id: UUID, db: AsyncSession, page: Page = Page()) -> List[TaskOut]:
        assigned_task_ids = select(TaskAssignee.task_id).where(TaskAssignee.user_id == user_id)
        result = await db.execute(
            page.apply(
                select(Task)
                .where(Task.task_id.in_(assigned_task_ids))
                .order_by(Task.created_at.desc(), Task.task_id)
            )
        )
        return [TaskOut.model_validate(t) for t in result.scalars().all()]

    @staticmethod
    async def get_team_tasks(
        user: User, everyone: bool, db: AsyncSession, page: Page = Page()
    ) -> List[TaskOut]:
        query = select(Task).order_by(Task.created_at.desc(), Task.task_id)
        if not everyone:
            department = func.coalesce(
                func.nullif(User.raw_user_meta_data["department"].astext, ""), "General"
            )
            teammates = select(User.id).where(
                func.lower(department) == (user.department or "General").lower()
            )
            assigned_task_ids = select(TaskAssignee.task_id).where(
                or_(TaskAssignee.user_id == user.id, TaskAssignee.user_id.in_(teammates))
            )
            query = query.where(Task.task_id.in_(assigned_task_ids))
        result = await db.execute(page.apply(query))
        return [TaskOut.model_validate(t) for t in result.scalars().all()]

    @staticmethod
    async def get_task_by_id(
        project_id: UUID,
        task_id: UUID,
        db: AsyncSession,
    ) -> TaskOut:
        """Fetch a single task by ID within a project."""
        project = await db.get(Project, project_id)
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project with id={project_id} not found.",
            )

        result = await db.execute(
            select(Task).where(
                Task.task_id == task_id,
                Task.project_id == project_id,
            )
        )
        task = result.scalar_one_or_none()
        if not task:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Task with id={task_id} not found in project {project_id}.",
            )

        return TaskOut.model_validate(task)

    @staticmethod
    async def update_task(
        project_id: UUID,
        task_id: UUID,
        data: TaskUpdate,
        db: AsyncSession,
        current_user: Optional[User] = None,
        background_tasks: Optional[BackgroundTasks] = None,
    ) -> TaskOut:
        """Update an existing task in a project using PATCH semantics."""
        project = await ProjectService.ensure_project_related(project_id, current_user, db)

        result = await db.execute(
            select(Task).where(
                Task.task_id == task_id,
                Task.project_id == project_id,
            )
        )
        task = result.scalar_one_or_none()
        if not task:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Task with id={task_id} not found in project {project_id}.",
            )

        update_data = data.model_dump(exclude_unset=True)
        for protected in ("project_id", "assigned_by", "task_id", "created_at", "updated_at"):
            update_data.pop(protected, None)

        new_team_id = update_data.get("team_id", task.team_id)
        if "team_id" in update_data and update_data["team_id"] is not None:
            await _validate_project_team(project_id, update_data["team_id"], db)

        new_assignee_ids = update_data.pop("assigned_to", None)
        added_ids: List[UUID] = []
        if new_assignee_ids is not None:
            unique_new_ids = await _validate_project_members(
                project_id, new_assignee_ids, db, team_id=new_team_id
            )
            old_ids = set(task.assigned_to)
            added_ids = [uid for uid in unique_new_ids if uid not in old_ids]

            await db.execute(delete(TaskAssignee).where(TaskAssignee.task_id == task_id))
            for uid in unique_new_ids:
                db.add(TaskAssignee(task_id=task_id, user_id=uid))
        elif "team_id" in update_data and new_team_id is not None and task.assigned_to:
            await _validate_project_members(
                project_id, task.assigned_to, db, team_id=new_team_id
            )

        for field, value in update_data.items():
            # team_id is the only nullable column (null = unassign the team); the rest are NOT NULL, so null is skipped.
            if value is None and field != "team_id":
                continue
            setattr(task, field, value)

        assigner_name = (
            current_user.full_name
            or (current_user.email.split("@")[0] if current_user.email else "A team lead")
        ) if current_user else "A team lead"

        if added_ids:
            _add_assignment_notifications(added_ids, task.title, project.project_name, assigner_name, db)

        await db.commit()
        await db.refresh(task, ["assignees"])

        if added_ids:
            await _dispatch_assignment_emails(
                added_ids, task, project.project_name, assigner_name, db, background_tasks
            )

        return TaskOut.model_validate(task)


# Module-level aliases
create_task = TaskService.create_task
get_all_tasks = TaskService.get_all_tasks
get_task_by_id = TaskService.get_task_by_id
update_task = TaskService.update_task
