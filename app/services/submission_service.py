"""
app/services/submission_service.py — Business logic for task submissions.
"""
from typing import List
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification
from app.models.role_permission import Permission, Role, RolePermission, UserRole
from app.models.submission import TaskSubmission
from app.models.task import Task, TaskAssignee, TaskStatus
from app.models.user import User
from app.schemas.submission import SubmissionCreate, SubmissionOut, TaskReviewRequest
from app.schemas.task import TaskOut
from app.services.project_service import ProjectService


class SubmissionService:
    @staticmethod
    async def create_submission(
        task_id: UUID,
        payload: SubmissionCreate,
        current_user: User,
        db: AsyncSession,
    ) -> SubmissionOut:
        """
        Creates a task submission record and moves the task to In Review.
        Protected: authenticated user assigned to that task only.
        """
        task = await db.get(Task, task_id)
        if not task:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Task with id={task_id} not found.",
            )

        assignee_res = await db.execute(
            select(TaskAssignee.user_id).where(
                TaskAssignee.task_id == task_id,
                TaskAssignee.user_id == current_user.id,
            )
        )
        if assignee_res.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. Only an assigned user can submit work for this task.",
            )

        if task.status in (TaskStatus.InReview, TaskStatus.Done):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This task is already in review or completed — no further submissions are accepted.",
            )

        submission = TaskSubmission(
            task_id=task_id,
            submitted_by=current_user.id,
            commit_link=payload.commit_link,
            notes=payload.notes,
        )
        task.status = TaskStatus.InReview
        db.add(submission)

        submitter_name = current_user.full_name or (
            current_user.email.split("@")[0] if current_user.email else "A team member"
        )
        if task.assigned_by and task.assigned_by != current_user.id:
            db.add(
                Notification(
                    user_id=task.assigned_by,
                    title=f"Task Ready for Review: {task.title}",
                    message=f"{submitter_name} submitted '{task.title}' for review.",
                    type="task",
                    is_read=False,
                )
            )

        await db.commit()
        await db.refresh(submission)

        return SubmissionOut(
            submission_id=submission.submission_id,
            task_id=submission.task_id,
            submitted_by=submission.submitted_by,
            submitted_by_name=submitter_name,
            commit_link=submission.commit_link,
            notes=submission.notes,
            submitted_at=submission.submitted_at,
            created_at=submission.created_at,
        )

    @staticmethod
    async def get_submissions_by_task(
        task_id: UUID,
        current_user: User,
        db: AsyncSession,
    ) -> List[SubmissionOut]:
        """
        Returns all submissions for a task.
        Protected: Tier 1 + Tier 2 only (check assign_task permission or admin/hr role).
        """
        task = await db.get(Task, task_id)
        if not task:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Task with id={task_id} not found.",
            )

        # Check Tier 1 (admin/hr) or Tier 2 (assign_task permission)
        is_authorized = False
        user_role = (current_user.role or "").lower()
        if any(r in user_role for r in ["admin", "hr", "cto", "head_of_operations"]):
            is_authorized = True

        if not is_authorized:
            # Check permissions
            perm_res = await db.execute(
                select(Permission.perm_desc)
                .join(RolePermission, RolePermission.perm_id == Permission.id)
                .join(Role, Role.id == RolePermission.role_id)
                .join(UserRole, UserRole.role_id == Role.id)
                .where(
                    UserRole.user_id == current_user.id,
                    func.trim(Permission.perm_desc) == "assign_task",
                )
            )
            if perm_res.scalar_one_or_none() is not None:
                is_authorized = True

        if not is_authorized:
            # Check role table entries
            role_res = await db.execute(
                select(Role.name, Role.role_desc)
                .join(UserRole, UserRole.role_id == Role.id)
                .where(UserRole.user_id == current_user.id)
            )
            for r_name, r_desc in role_res.all():
                combo = f"{r_name or ''} {r_desc or ''}".lower()
                if any(k in combo for k in ["admin", "hr", "cto", "head"]):
                    is_authorized = True
                    break

        if not is_authorized:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. Requires Tier 1 (admin/hr) or Tier 2 (assign_task permission).",
            )

        await ProjectService.ensure_project_related(task.project_id, current_user, db)

        stmt = (
            select(TaskSubmission, User)
            .outerjoin(User, User.id == TaskSubmission.submitted_by)
            .where(TaskSubmission.task_id == task_id)
            .order_by(TaskSubmission.submitted_at.desc())
        )
        result = await db.execute(stmt)

        submissions: List[SubmissionOut] = []
        for sub, u in result.all():
            submitter_name = None
            if u:
                submitter_name = u.full_name or (
                    u.email.split("@")[0] if u.email else None
                )
            submissions.append(
                SubmissionOut(
                    submission_id=sub.submission_id,
                    task_id=sub.task_id,
                    submitted_by=sub.submitted_by,
                    submitted_by_name=submitter_name,
                    commit_link=sub.commit_link,
                    notes=sub.notes,
                    submitted_at=sub.submitted_at,
                    created_at=sub.created_at,
                )
            )

        return submissions

    @staticmethod
    async def review_task(
        task_id: UUID,
        payload: TaskReviewRequest,
        current_user: User,
        db: AsyncSession,
    ) -> TaskOut:
        """Approve (-> Done) or reject (-> In Progress) a task currently in In Review."""
        task = await db.get(Task, task_id)
        if not task:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Task with id={task_id} not found.",
            )

        if task.status != TaskStatus.InReview:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Task must be in 'In Review' status to be reviewed (current: '{task.status.value}').",
            )

        if task.assigned_by != current_user.id:
            await ProjectService.ensure_project_related(task.project_id, current_user, db)

        reviewer_name = current_user.full_name or (
            current_user.email.split("@")[0] if current_user.email else "A reviewer"
        )
        if payload.decision == "approve":
            task.status = TaskStatus.Done
            notif_title = f"Task Approved: {task.title}"
            notif_msg = f"'{task.title}' was approved and marked Done by {reviewer_name}."
        else:
            task.status = TaskStatus.InProgress
            notif_title = f"Changes Requested: {task.title}"
            feedback = f" Feedback: {payload.feedback}" if payload.feedback else ""
            notif_msg = f"{reviewer_name} requested changes on '{task.title}'.{feedback}"

        for uid in task.assigned_to:
            db.add(
                Notification(
                    user_id=uid,
                    title=notif_title,
                    message=notif_msg,
                    type="task",
                    is_read=False,
                )
            )

        await db.commit()
        await db.refresh(task, ["assignees"])
        return TaskOut.model_validate(task)
