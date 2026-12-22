"""
app/api/v1/routers/auth_router.py — Signup, Login, Employee Creation, and Me endpoints.
"""
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user, require_permission
from app.core.database import get_db
from app.models.user import User
from app.schemas.user import (
    AssignRoleRequest,
    AssignRoleResponse,
    AttachPermissionRequest,
    AttachPermissionResponse,
    CountResponse,
    EmployeeCreate,
    RoleSingleResponse,
    RolesListResponse,
    Token,
    UserCreate,
    UserLogin,
    UserOut,
    UserRolesListResponse,
)
from app.services.auth_service import AuthService

router = APIRouter(tags=["Authentication"])


@router.post("/auth/signup", response_model=Token, status_code=status.HTTP_201_CREATED)
async def signup(payload: UserCreate, db: AsyncSession = Depends(get_db)):
    """Register a new user and return a JWT token."""
    return await AuthService.signup(db, payload)


@router.post("/auth/login", response_model=Token)
async def login(payload: UserLogin, db: AsyncSession = Depends(get_db)):
    """Authenticate user credentials and return a JWT token."""
    return await AuthService.login(db, payload)


@router.post("/auth/create-employee", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_employee(
    payload: EmployeeCreate,
    current_user: User = Depends(require_permission("manage_role")),
    db: AsyncSession = Depends(get_db),
):
    """Create an employee login account. Protected: requires 'manage_role' permission."""
    return await AuthService.create_employee(db, payload)


@router.get("/auth/me", response_model=UserOut)
async def get_me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return the currently authenticated user."""
    return await AuthService.get_me(db, current_user)


@router.get("/users", response_model=List[UserOut])
async def list_users(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all registered users (for team member assignment)."""
    return await AuthService.get_all_users(db)


@router.get("/roles", response_model=RolesListResponse)
async def list_roles(
    current_user: User = Depends(require_permission("view_roles")),
    db: AsyncSession = Depends(get_db),
):
    """List all roles with their permissions. Protected: requires 'view_roles' permission."""
    _ = current_user
    return await AuthService.get_all_roles(db)


@router.get("/roles/user/{user_id}", response_model=UserRolesListResponse)
async def get_user_roles(
    user_id: UUID,
    current_user: User = Depends(require_permission("view_roles")),
    db: AsyncSession = Depends(get_db),
):
    """List all roles assigned to a specific user. Protected: requires 'view_roles' permission."""
    _ = current_user
    return await AuthService.get_user_roles(user_id, db)


@router.post("/roles/assign", response_model=AssignRoleResponse, status_code=status.HTTP_201_CREATED)
async def assign_role_to_user(
    payload: AssignRoleRequest,
    current_user: User = Depends(require_permission("manage_roles")),
    db: AsyncSession = Depends(get_db),
):
    """Assign a role to a user. Protected: requires 'manage_roles' permission."""
    return await AuthService.assign_role(payload, current_user, db)


@router.delete("/roles/revoke", response_model=CountResponse)
async def revoke_role_from_user(
    payload: AssignRoleRequest,
    current_user: User = Depends(require_permission("manage_roles")),
    db: AsyncSession = Depends(get_db),
):
    """Revoke a role from a user. Protected: requires 'manage_roles' permission."""
    _ = current_user
    return await AuthService.revoke_role(payload, db)


@router.get("/roles/{role_id}", response_model=RoleSingleResponse)
async def get_role_by_id(
    role_id: UUID,
    current_user: User = Depends(require_permission("view_roles")),
    db: AsyncSession = Depends(get_db),
):
    """Fetch a single role by ID with its permissions. Protected: requires 'view_roles' permission."""
    _ = current_user
    return await AuthService.get_role_by_id(role_id, db)


@router.post(
    "/roles/{role_id}/permissions",
    response_model=AttachPermissionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def attach_permission_to_role(
    role_id: UUID,
    payload: AttachPermissionRequest,
    current_user: User = Depends(require_permission("manage_roles")),
    db: AsyncSession = Depends(get_db),
):
    """Attach a permission to a role. Protected: requires 'manage_roles' permission."""
    _ = current_user
    return await AuthService.attach_permission(role_id, payload, db)


@router.delete("/roles/{role_id}/permissions/{permission_id}", response_model=CountResponse)
async def detach_permission_from_role(
    role_id: UUID,
    permission_id: UUID,
    current_user: User = Depends(require_permission("manage_roles")),
    db: AsyncSession = Depends(get_db),
):
    """Detach a permission from a role. Protected: requires 'manage_roles' permission."""
    _ = current_user
    return await AuthService.detach_permission(role_id, permission_id, db)
