"""
app/api/v1/routers/submission_router.py — Endpoints for task submissions.
"""
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user, require_permission
from app.core.database import get_db
from app.models.user import User
from app.schemas.submission import SubmissionCreate, SubmissionOut, TaskReviewRequest
from app.schemas.task import TaskOut
from app.services.submission_service import SubmissionService

router = APIRouter(prefix="/tasks", tags=["Submissions"])
submission_router = router


@router.post(
    "/{task_id}/submissions",
    response_model=SubmissionOut,
    status_code=status.HTTP_201_CREATED,
)
@router.post(
    "/{task_id}/submissions/",
    response_model=SubmissionOut,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
async def create_task_submission(
    task_id: UUID,
    payload: SubmissionCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Create a new task submission and move the task to In Review.
    Protected: authenticated user assigned to that task only.
    """
    return await SubmissionService.create_submission(
        task_id=task_id,
        payload=payload,
        current_user=current_user,
        db=db,
    )


@router.get(
    "/{task_id}/submissions",
    response_model=List[SubmissionOut],
)
@router.get(
    "/{task_id}/submissions/",
    response_model=List[SubmissionOut],
    include_in_schema=False,
)
async def get_task_submissions(
    task_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Fetch all submissions for a task.
    Protected: staff, or a user holding the assign_task permission.
    """
    return await SubmissionService.get_submissions_by_task(
        task_id=task_id,
        current_user=current_user,
        db=db,
    )


@router.post(
    "/{task_id}/review",
    response_model=TaskOut,
)
async def review_task_submission(
    task_id: UUID,
    payload: TaskReviewRequest,
    current_user: User = Depends(require_permission("assign_task")),
    db: AsyncSession = Depends(get_db),
):
    """
    Senior review for a submitted task. Requires 'assign_task' permission.
    Approve marks the task as Done; reject returns it to In Progress. You cannot review your own submission.
    """
    return await SubmissionService.review_task(
        task_id=task_id,
        payload=payload,
        current_user=current_user,
        db=db,
    )
