"""
app/core/auth.py — JWT token utilities and password hashing.
"""
from datetime import datetime, timedelta, timezone
from typing import Optional

from jose import JWTError, jwt
import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import func, select

from app.core.config import settings
from app.core.database import get_db

SECRET_KEY = settings.SECRET_KEY
ALGORITHM = settings.ALGORITHM
ACCESS_TOKEN_EXPIRE_MINUTES = settings.ACCESS_TOKEN_EXPIRE_MINUTES

bearer_scheme = HTTPBearer(auto_error=False)


# ─────────────────────────────────────────────────────────────
#  Password Utilities
# ─────────────────────────────────────────────────────────────

def get_password_hash(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8")[:72], bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8")[:72], hashed_password.encode("utf-8")
        )
    except ValueError:
        return False


# ─────────────────────────────────────────────────────────────
#  JWT Utilities
# ─────────────────────────────────────────────────────────────

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )


# ─────────────────────────────────────────────────────────────
#  FastAPI Dependency — Current User
# ─────────────────────────────────────────────────────────────

async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
):
    """Validate Bearer token and return the current user from DB."""
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    from app.models.user import User  # avoid circular import

    payload = decode_token(credentials.credentials)
    user_id: str = payload.get("sub")

    # Single-purpose tokens (email verification) are not sessions.
    if payload.get("purpose"):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")

    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing subject claim",
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    user.role_names = await _load_role_names(db, user)
    return user


# ─────────────────────────────────────────────────────────────
#  Roles
#  Sources: user_role table, plus raw_app_meta_data (server-writable only).
#  Compared lower-case. Anything unknown is treated as not allowed.
# ─────────────────────────────────────────────────────────────

ADMIN_ROLES = frozenset({"admin", "cto", "head_of_operations"})
STAFF_ROLES = ADMIN_ROLES | {"hr", "hr_manager"}


async def _load_role_names(db: AsyncSession, user) -> frozenset:
    from app.models.role_permission import Role, UserRole

    result = await db.execute(
        select(Role.name)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user.id)
    )
    names = {r.strip().lower() for r in result.scalars().all() if r}
    names.add(user.role.strip().lower())
    return frozenset(names)


def _roles(user) -> frozenset:
    return getattr(user, "role_names", frozenset())


def is_staff(user) -> bool:
    return bool(_roles(user) & STAFF_ROLES)


def is_internal(user) -> bool:
    """Any employee. A self-registered account only holds 'candidate'."""
    return bool(_roles(user) - {"candidate"})


async def require_staff(current_user=Depends(get_current_user)):
    if not is_staff(current_user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Access denied. HR or admin only.")
    return current_user


async def require_admin(current_user=Depends(get_current_user)):
    if not _roles(current_user) & ADMIN_ROLES:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Access denied. Admin only.")
    return current_user


async def require_internal(current_user=Depends(get_current_user)):
    if not is_internal(current_user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Access denied. Employees only.")
    return current_user


# ─────────────────────────────────────────────────────────────
#  RBAC Dependency — Role + Permission Check
# ─────────────────────────────────────────────────────────────

def require_role_and_permission(role_name: str, permission_name: str):
    """
    Returns a FastAPI dependency that verifies the current user has the given
    role AND permission, resolved through the user_role and role_permission
    junction tables.
    """
    from app.models.role_permission import Permission, Role, RolePermission, UserRole
    from app.models.user import User

    async def dependency(
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        clean_role = role_name.strip()
        clean_perm = permission_name.strip()

        # Check if user has the role (by name or role_desc, case-insensitive)
        role_result = await db.execute(
            select(Role.name, Role.role_desc)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(
                UserRole.user_id == current_user.id,
                (Role.name.ilike(clean_role)) | (Role.role_desc.ilike(clean_role))
            )
        )
        matched_role = role_result.first()
        if not matched_role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Requires role: {clean_role}.",
            )

        # Check if role has the permission (with stripped whitespace)
        perm_result = await db.execute(
            select(Permission.perm_desc)
            .join(RolePermission, RolePermission.perm_id == Permission.id)
            .join(Role, Role.id == RolePermission.role_id)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(
                UserRole.user_id == current_user.id,
                (Role.name.ilike(clean_role)) | (Role.role_desc.ilike(clean_role))
            )
        )
        granted_perms = {p.strip() for p in perm_result.scalars().all() if p is not None}
        if clean_perm not in granted_perms:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Requires permission: {clean_perm}.",
            )

        return current_user

    return dependency


async def has_permission(user, permission_name: str, db: AsyncSession) -> bool:
    """True if the user's role grants the permission (matched on name or trimmed perm_desc)."""
    from app.models.role_permission import Permission, Role, RolePermission, UserRole

    clean_perm = permission_name.strip()
    result = await db.execute(
        select(Permission.id)
        .join(RolePermission, RolePermission.perm_id == Permission.id)
        .join(Role, Role.id == RolePermission.role_id)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(
            UserRole.user_id == user.id,
            (Permission.name == clean_perm) | (func.trim(Permission.perm_desc) == clean_perm),
        )
    )
    return result.scalars().first() is not None


def require_permission(permission_name: str):
    """Verify the current user's role grants the given permission."""
    from app.models.user import User

    clean_perm = permission_name.strip()

    async def dependency(
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        if not await has_permission(current_user, clean_perm, db):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Requires permission: {clean_perm}.",
            )
        return current_user

    return dependency


async def require_verified(current_user=Depends(get_current_user)):
    """Records are matched by email, so an applicant must have proved they own it."""
    if not is_internal(current_user) and not current_user.email_confirmed_at:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Verify your email first. Check your inbox, or sign in again for a new link.",
        )
    return current_user
