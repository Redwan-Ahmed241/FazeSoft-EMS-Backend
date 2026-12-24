"""
app/api/v1/routers/project_router.py — Project endpoints.
"""
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user, require_internal, require_permission
from app.core.database import get_db
from app.core.pagination import Page, page_params
from app.models.user import User
from app.schemas.project import ProjectCreate, ProjectOut, ProjectListOut, ProjectUpdate
from app.schemas.user import UserOut
from app.services.project_service import ProjectService
from app.services.auth_service import AuthService

router = APIRouter(
    prefix="/projects",
    tags=["Projects"],
    dependencies=[Depends(require_internal)],
)

require_project_creator = require_permission("create_project")
require_project_delete = require_permission("project_delete")


@router.get("/managers", response_model=List[UserOut])
async def list_project_managers(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all users who can be assigned as project managers (CTOs and Head of Operations)."""
    managers = await ProjectService.get_eligible_managers(db)
    out = []
    for m in managers:
        out.append(await AuthService.get_me(db, m))
    return out


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
@router.post("/", response_model=ProjectOut, status_code=status.HTTP_201_CREATED, include_in_schema=False)
async def create_project(
    payload: ProjectCreate,
    current_user: User = Depends(require_project_creator),
    db: AsyncSession = Depends(get_db),
):
    """Create a new project. Restricted to Admin users with create_project permission."""
    return await ProjectService.create_project(db, payload, current_user)


@router.get("", response_model=List[ProjectListOut])
@router.get("/", response_model=List[ProjectListOut], include_in_schema=False)
async def list_projects(
    current_user: User = Depends(require_internal),
    db: AsyncSession = Depends(get_db),
    page: Page = Depends(page_params),
):
    """Return a lightweight list of all projects."""
    projects = await ProjectService.get_all_projects(db, page)
    return [ProjectListOut.model_validate(p) for p in projects]


@router.put("/{project_id}", response_model=ProjectOut)
async def update_project(
    project_id: UUID,
    payload: ProjectUpdate,
    current_user: User = Depends(require_project_delete),
    db: AsyncSession = Depends(get_db),
):
    """Update editable project fields. Requires the project_delete permission."""
    return await ProjectService.update_project(db, project_id, payload, current_user)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: UUID,
    current_user: User = Depends(require_project_delete),
    db: AsyncSession = Depends(get_db),
):
    """Delete a project (also removes its project-team links). Requires the project_delete permission."""
    await ProjectService.delete_project(db, project_id)
    return None


@router.get("/mine", response_model=List[ProjectOut])
@router.get("/mine/", response_model=List[ProjectOut], include_in_schema=False)
async def get_my_projects(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    page: Page = Depends(page_params),
):
    """
    Return projects where the current user is a team member
    (via team_member + project_teams) or manager_id === current_user.id.
    """
    projects = await ProjectService.get_my_projects(current_user, db, page)
    return [ProjectOut.model_validate(p) for p in projects]


@router.get("/{project_id}", response_model=ProjectOut)
async def get_project(
    project_id: UUID,
    current_user: User = Depends(require_internal),
    db: AsyncSession = Depends(get_db),
):
    """Fetch a single project by ID. Restricted to users related to the project (manager, CTO, or team member)."""
    return await ProjectService.ensure_project_related(project_id, current_user, db)
