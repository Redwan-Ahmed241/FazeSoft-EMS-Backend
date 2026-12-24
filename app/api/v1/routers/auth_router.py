"""
app/api/v1/routers/auth_router.py — Signup, Login, Employee Creation, and Me endpoints.
"""
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rate_limit
from app.core.auth import get_current_user, require_admin, require_internal, require_permission, require_staff
from app.core.database import get_db
from app.core.pagination import Page, page_params
from app.models.user import User
from app.schemas.user import (
    AssignRoleRequest,
    AttachPermissionRequest,
    CountData,
    EmployeeCreate,
    ProfileUpdate,
    RolePermissionItemOut,
    RoleWithPermissionsOut,
    Token,
    UserCreate,
    UserLogin,
    UserOut,
    UserRoleOut,
    UserRoleWithRoleOut,
)
from app.services import verification
from app.services.auth_service import AuthService

router = APIRouter(tags=["Authentication"])

@router.post("/auth/signup", response_model=Token, status_code=status.HTTP_201_CREATED)
async def signup(
    payload: UserCreate, request: Request, db: AsyncSession = Depends(get_db)
):
    """Register a new user and return a JWT token."""
    await rate_limit.hit(db, f"signup:{rate_limit.client_ip(request)}", 10, 3600)
    token = await AuthService.signup(db, payload)
    await verification.send_link(await db.get(User, token.user.id))
    return token


@router.post("/auth/login", response_model=Token)
async def login(
    payload: UserLogin, request: Request, db: AsyncSession = Depends(get_db)
):
    """Authenticate user credentials and return a JWT token."""
    ip = rate_limit.client_ip(request)
    await rate_limit.hit(db, f"login-ip:{ip}", 50, 900)
    await rate_limit.hit(db, f"login:{ip}:{payload.email.lower()}", 10, 900)
    token = await AuthService.login(db, payload)
    user = await db.get(User, token.user.id)
    if token.user.role.lower() == "candidate" and not user.email_confirmed_at:
        try:
            await rate_limit.hit(db, f"verify-mail:{user.id}", 3, 3600)
        except HTTPException:
            pass  # already sent enough; the login itself still succeeds
        else:
            await verification.send_link(user)
    return token


@router.post("/auth/create-employee", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_employee(
    payload: EmployeeCreate,
    current_user: User = Depends(require_permission("manage_roles")),
    db: AsyncSession = Depends(get_db),
):
    """Create an employee login account. Protected: requires 'manage_roles' permission."""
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
    current_user: User = Depends(require_internal),
    db: AsyncSession = Depends(get_db),
    page: Page = Depends(page_params),
):
    """List all registered users (for team member assignment)."""
    return await AuthService.get_all_users(db, page)


@router.put("/auth/me", response_model=UserOut)
async def update_me(
    payload: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await AuthService.update_profile(db, current_user, payload)


@router.get("/roles", response_model=List[RoleWithPermissionsOut])
async def list_roles(
    current_user: User = Depends(require_permission("view_roles")),
    db: AsyncSession = Depends(get_db),
):
    """List all roles with their permissions. Protected: requires 'view_roles' permission."""
    _ = current_user
    return await AuthService.get_all_roles(db)


@router.get("/roles/user/{user_id}", response_model=List[UserRoleWithRoleOut])
async def get_user_roles(
    user_id: UUID,
    current_user: User = Depends(require_permission("view_roles")),
    db: AsyncSession = Depends(get_db),
):
    """List all roles assigned to a specific user. Protected: requires 'view_roles' permission."""
    _ = current_user
    return await AuthService.get_user_roles(user_id, db)


@router.post("/roles/assign", response_model=UserRoleOut, status_code=status.HTTP_201_CREATED)
async def assign_role_to_user(
    payload: AssignRoleRequest,
    current_user: User = Depends(require_permission("manage_roles")),
    db: AsyncSession = Depends(get_db),
):
    """Assign a role to a user. Protected: requires 'manage_roles' permission."""
    return await AuthService.assign_role(payload, current_user, db)


@router.delete("/roles/revoke", response_model=CountData)
async def revoke_role_from_user(
    user_id: UUID,
    role_id: UUID,
    current_user: User = Depends(require_permission("manage_roles")),
    db: AsyncSession = Depends(get_db),
):
    """Revoke a role from a user, e.g. DELETE /roles/revoke?user_id=...&role_id=.... Protected: requires 'manage_roles' permission."""
    payload = AssignRoleRequest(user_id=user_id, role_id=role_id)
    return await AuthService.revoke_role(payload, current_user, db)


@router.get("/roles/{role_id}", response_model=RoleWithPermissionsOut)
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
    response_model=RolePermissionItemOut,
    status_code=status.HTTP_201_CREATED,
)
async def attach_permission_to_role(
    role_id: UUID,
    payload: AttachPermissionRequest,
    current_user: User = Depends(require_permission("manage_roles")),
    db: AsyncSession = Depends(get_db),
):
    """Attach a permission to a role. Protected: requires 'manage_roles' permission."""
    return await AuthService.attach_permission(role_id, payload, current_user, db)


@router.delete("/roles/{role_id}/permissions/{permission_id}", response_model=CountData)
async def detach_permission_from_role(
    role_id: UUID,
    permission_id: UUID,
    current_user: User = Depends(require_permission("manage_roles")),
    db: AsyncSession = Depends(get_db),
):
    """Detach a permission from a role. Protected: requires 'manage_roles' permission."""
    return await AuthService.detach_permission(role_id, permission_id, current_user, db)


def _page(body: str) -> HTMLResponse:
    return HTMLResponse(
        "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
        f"<body style='font-family:sans-serif;text-align:center;padding:3rem'>{body}</body>",
        headers={"Referrer-Policy": "no-referrer", "Cache-Control": "no-store"},
    )


@router.get("/auth/verify", response_class=HTMLResponse)
async def verify_page():
    """A button, not an action: mail scanners open links on their own."""
    return _page("<h2>Verify your email</h2><form method=post><button>Verify</button></form>")


@router.post("/auth/verify", response_class=HTMLResponse)
async def verify_email(token: str, db: AsyncSession = Depends(get_db)):
    await verification.confirm(db, token)
    return _page("<h2>Email verified</h2><p>You can return to the app.</p>")
