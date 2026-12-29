"""
app/api/v1/routers/auth_router.py — Signup, Login, Employee Creation, and Me endpoints.
"""
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rate_limit
from app.core.database import get_db
from app.services import verification
from app.core.auth import get_current_user, require_admin, require_internal, require_staff
from app.models.user import User
from typing import List
from uuid import UUID
from sqlalchemy import select, func

from app.models.role_permission import Permission, Role, RolePermission, UserRole
from app.schemas.user import (
    UserCreate,
    UserLogin,
    UserOut,
    Token,
    EmployeeCreate,
    ProfileUpdate,
    RoleChangeRequest,
    MessageResponse,
    ForgotPasswordRequest,
    VerifyOTPRequest,
    VerifyOTPResponse,
    ResetPasswordRequest,
    DeleteAccountRequest,
)


def require_permission(permission_name: str):
    """FastAPI dependency that verifies the current user has the required permission."""
    clean_perm = permission_name.strip()

    async def dependency(
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        result = await db.execute(
            select(Permission.perm_desc)
            .join(RolePermission, RolePermission.perm_id == Permission.id)
            .join(Role, Role.id == RolePermission.role_id)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(
                UserRole.user_id == current_user.id,
                func.trim(Permission.perm_desc) == clean_perm,
            )
        )
        granted = {p.strip() for p in result.scalars().all() if p is not None}
        if clean_perm not in granted:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Requires permission: {clean_perm}.",
            )
        return current_user

    return dependency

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
    current_user: User = Depends(require_permission("change_role")),
    db: AsyncSession = Depends(get_db),
):
    """Create an employee login account. Protected: requires 'change_role' permission."""
    return await AuthService.create_employee(db, payload)


@router.get("/auth/me", response_model=UserOut)
async def get_me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return the currently authenticated user."""
    return await AuthService.get_me(db, current_user)


@router.post("/auth/forgot-password", response_model=MessageResponse)
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Request a 6-digit email OTP to reset a forgotten password."""
    # Keyed on what the caller typed, so the limit gives away nothing about the account.
    await rate_limit.hit(db, f"forgot-ip:{rate_limit.client_ip(request)}", 20, 3600)
    await rate_limit.hit(db, f"forgot-email:{payload.email.strip().lower()}", 5, 3600)
    return await AuthService.forgot_password(db, payload, background_tasks)


@router.post("/auth/verify-otp", response_model=VerifyOTPResponse)
async def verify_otp(
    payload: VerifyOTPRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Verify a password reset OTP and return a short-lived signed reset token."""
    await rate_limit.hit(db, f"otp-ip:{rate_limit.client_ip(request)}", 30, 900)
    return await AuthService.verify_otp(db, payload)


@router.post("/auth/reset-password", response_model=MessageResponse)
async def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Reset the user's password using a valid reset token obtained from verify-otp."""
    await rate_limit.hit(db, f"otp-ip:{rate_limit.client_ip(request)}", 30, 900)
    return await AuthService.reset_password(db, payload)


@router.post("/auth/me/delete-otp", response_model=MessageResponse)
async def request_delete_account_otp(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Request an email OTP to confirm account deletion (for passwordless/OAuth accounts)."""
    return await AuthService.request_delete_account_otp(db, current_user)


@router.delete("/auth/me", response_model=MessageResponse)
async def delete_me(
    payload: DeleteAccountRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Soft-delete the currently authenticated user's account after confirmation."""
    # Keyed on the account: a stolen token must not allow unlimited password guesses.
    await rate_limit.hit(db, f"delete-me:{current_user.id}", 5, 900)
    return await AuthService.delete_me(db, current_user, payload)


@router.get("/auth/users", response_model=List[UserOut])
@router.get("/users", response_model=List[UserOut])
async def list_users(
    current_user: User = Depends(require_internal),
    db: AsyncSession = Depends(get_db),
):
    """List all registered users (for team member assignment)."""
    return await AuthService.get_all_users(db)


@router.put("/auth/me", response_model=UserOut)
async def update_me(
    payload: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await AuthService.update_profile(db, current_user, payload)


@router.patch("/users/{user_id}/role", response_model=UserOut)
async def change_user_role_endpoint(
    user_id: UUID,
    payload: RoleChangeRequest,
    current_user: User = Depends(require_permission("change_role")),
    db: AsyncSession = Depends(get_db),
):
    """
    Change the role of a target user.
    Protected: current user must have 'change_role' permission.
    """
    return await AuthService.change_user_role(
        target_user_id=user_id,
        role_name=payload.role_name,
        current_user=current_user,
        db=db,
    )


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
