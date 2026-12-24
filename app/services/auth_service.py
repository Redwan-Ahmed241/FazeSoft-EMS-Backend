"""
app/services/auth_service.py — Business logic for authentication & user management.
"""
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from sqlalchemy.orm import selectinload

from app.models.user import User
from app.models.role_permission import Role, UserRole, Permission, RolePermission
from app.schemas.user import (
    AssignRoleRequest,
    AttachPermissionRequest,
    CountData,
    EmployeeCreate,
    PermissionOut,
    ProfileUpdate,
    RoleBasicOut,
    RolePermissionItemOut,
    RolePermissionOut,
    RoleWithPermissionsOut,
    Token,
    UserCreate,
    UserLogin,
    UserOut,
    UserRoleOut,
    UserRoleWithRoleOut,
)
from app.core.auth import ADMIN_ROLES, get_password_hash, verify_password, create_access_token
from app.core.pagination import Page


async def _resolve_rbac_role(db: AsyncSession, user_id) -> tuple[str, Optional[str], Optional[str], list[str]]:
    """Look up the user's role and permissions from the user_role → role → permission tables."""
    result = await db.execute(
        select(Role.name, Role.role_desc)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_id)
    )
    row = result.first()

    perm_result = await db.execute(
        select(Permission.perm_desc)
        .join(RolePermission, RolePermission.perm_id == Permission.id)
        .join(Role, Role.id == RolePermission.role_id)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_id)
    )
    permissions = [p.strip() for p in perm_result.scalars().all() if p is not None]

    if row:
        name, desc = row
        return (name or desc or "Candidate", name, desc, permissions)
    return ("Candidate", "Candidate", "Candidate", permissions)


def _user_out(user: User, role_info: tuple[str, Optional[str], Optional[str], list[str]]) -> UserOut:
    """Build a UserOut with the RBAC-resolved role and permissions."""
    role_str, role_name, role_desc, perms = role_info
    data = UserOut.model_validate(user)
    data.role = role_str
    data.role_name = role_name
    data.role_desc = role_desc
    data.permissions = perms
    return data


def _is_cto(user: User) -> bool:
    return "cto" in getattr(user, "role_names", frozenset())


def _is_admin_level(role_name: Optional[str]) -> bool:
    return (role_name or "").strip().lower() in ADMIN_ROLES


def _forbid(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


async def _user_holds_admin_role(db: AsyncSession, user_id: UUID) -> bool:
    res = await db.execute(
        select(Role.name).join(UserRole, UserRole.role_id == Role.id).where(UserRole.user_id == user_id)
    )
    return any(_is_admin_level(name) for name in res.scalars().all())


async def _check_may_change_roles(db: AsyncSession, actor: User, target_user_id: UUID, role: Role) -> None:
    """Role changes are the CTO's power: everyone else may manage only non-admin staff."""
    if target_user_id == actor.id:
        raise _forbid("You cannot change your own role.")
    if _is_cto(actor):
        return
    if _is_admin_level(role.name):
        raise _forbid("Only the CTO can grant or revoke this role.")
    if await _user_holds_admin_role(db, target_user_id):
        raise _forbid("Only the CTO can change the roles of an admin.")


async def _check_may_edit_role_permissions(db: AsyncSession, actor: User, role: Role) -> None:
    """What a role may do is the CTO's call, except for ordinary roles the actor does not hold."""
    if _is_cto(actor):
        return
    if _is_admin_level(role.name):
        raise _forbid("Only the CTO can change the permissions of an admin role.")
    if (role.name or "").strip().lower() in getattr(actor, "role_names", frozenset()):
        raise _forbid("You cannot change the permissions of your own role.")


class AuthService:
    @staticmethod
    async def signup(db: AsyncSession, payload: UserCreate) -> Token:
        result = await db.execute(select(User).where(User.email == payload.email))
        existing = result.scalar_one_or_none()

        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )

        user = User(
            email=payload.email,
            encrypted_password=get_password_hash(payload.password),
            raw_user_meta_data={"full_name": payload.full_name},
            raw_app_meta_data={},
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)

        role = await _resolve_rbac_role(db, user.id)
        token = create_access_token(data={"sub": str(user.id)})
        return Token(access_token=token, user=_user_out(user, role))

    @staticmethod
    async def login(db: AsyncSession, payload: UserLogin) -> Token:
        result = await db.execute(select(User).where(User.email == payload.email))
        user = result.scalar_one_or_none()

        if not user or not verify_password(payload.password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password.",
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account has been deactivated.",
            )

        role = await _resolve_rbac_role(db, user.id)
        token = create_access_token(data={"sub": str(user.id)})
        return Token(access_token=token, user=_user_out(user, role))

    @staticmethod
    async def create_employee(db: AsyncSession, payload: EmployeeCreate) -> UserOut:
        result = await db.execute(select(User).where(User.email == payload.email))
        existing = result.scalar_one_or_none()

        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )

        user = User(
            email=payload.email,
            encrypted_password=get_password_hash(payload.password),
raw_user_meta_data={
                "full_name": payload.full_name,
                "job_title": payload.job_title,
                "department": payload.department,
                "employment_status": payload.employment_status,
            },
            email_confirmed_at=datetime.now(timezone.utc),  # staff vouch for it
        )
        db.add(user)
        await db.flush()  # runs the INSERT so on_auth_user_created can assign Candidate

        # on_auth_user_created assigns Candidate to every new auth.users row.
        # Overwrite it with Intern, the role this endpoint actually grants.
        # raw_app_meta_data.role is kept in sync by the on_user_role_changed
        # DB trigger (alembic/versions/0012_legacy_script_objects.py) — nothing here writes it.
        intern_role_result = await db.execute(
            select(Role).where((Role.name == "Intern") | (Role.role_desc == "Intern"))
        )
        intern_role = intern_role_result.scalars().first()
        if intern_role is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Intern role is not configured.",
            )
        await db.execute(delete(UserRole).where(UserRole.user_id == user.id))
        db.add(UserRole(user_id=user.id, role_id=intern_role.id))

        await db.commit()
        await db.refresh(user)

        role = await _resolve_rbac_role(db, user.id)
        return _user_out(user, role)

    @staticmethod
    async def get_all_users(db: AsyncSession, page: Page = Page()) -> list[UserOut]:
        result = await db.execute(
            page.apply(
                select(User)
                .where(User.deleted_at.is_(None), User.banned_until.is_(None))
                .order_by(User.created_at.desc(), User.id)
            )
        )
        users = result.scalars().all()
        if not users:
            return []

        user_ids = [u.id for u in users]

        # Bulk query roles for all users
        role_stmt = (
            select(UserRole.user_id, Role.name, Role.role_desc)
            .join(Role, Role.id == UserRole.role_id)
            .where(UserRole.user_id.in_(user_ids))
        )
        role_rows = (await db.execute(role_stmt)).all()
        user_roles = {r[0]: (r[1], r[2]) for r in role_rows}

        # Bulk query permissions for all users
        perm_stmt = (
            select(UserRole.user_id, Permission.perm_desc)
            .join(Role, Role.id == UserRole.role_id)
            .join(RolePermission, RolePermission.role_id == Role.id)
            .join(Permission, Permission.id == RolePermission.perm_id)
            .where(UserRole.user_id.in_(user_ids))
        )
        perm_rows = (await db.execute(perm_stmt)).all()
        user_perms: dict[UUID, list[str]] = {}
        for uid, pdesc in perm_rows:
            if pdesc:
                user_perms.setdefault(uid, []).append(pdesc.strip())

        out = []
        for u in users:
            role_data = user_roles.get(u.id)
            if role_data:
                r_name, r_desc = role_data
                role_str = r_name or r_desc or "Candidate"
            else:
                role_str, r_name, r_desc = "Candidate", "Candidate", "Candidate"
            perms = user_perms.get(u.id, [])
            out.append(_user_out(u, (role_str, r_name, r_desc, perms)))
        return out

    @staticmethod
    async def get_me(db: AsyncSession, user: User) -> UserOut:
        role = await _resolve_rbac_role(db, user.id)
        return _user_out(user, role)

    @staticmethod
    def _serialize_role(role: Role) -> RoleWithPermissionsOut:
        return RoleWithPermissionsOut(
            id=role.id,
            name=role.name or role.role_desc or "",
            created_at=role.created_at,
            role_permissions=[
                RolePermissionOut(
                    id=rp.id,
                    role_id=rp.role_id,
                    permission_id=rp.perm_id,
                    permission=PermissionOut(
                        id=rp.permission.id,
                        name=rp.permission.name or (rp.permission.perm_desc or "").strip(),
                        created_at=rp.permission.created_at,
                    ),
                )
                for rp in role.role_permissions
                if rp.permission is not None
            ],
        )

    @staticmethod
    async def get_all_roles(db: AsyncSession) -> list[RoleWithPermissionsOut]:
        """List all roles with their assigned permissions."""
        result = await db.execute(
            select(Role)
            .options(selectinload(Role.role_permissions).selectinload(RolePermission.permission))
            .order_by(Role.created_at.asc())
        )
        return [AuthService._serialize_role(role) for role in result.scalars().all()]

    @staticmethod
    async def get_role_by_id(role_id: UUID, db: AsyncSession) -> RoleWithPermissionsOut:
        """Fetch a single role by ID with its permissions."""
        result = await db.execute(
            select(Role)
            .options(selectinload(Role.role_permissions).selectinload(RolePermission.permission))
            .where(Role.id == role_id)
        )
        role = result.scalar_one_or_none()
        if not role:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found.")
        return AuthService._serialize_role(role)

    @staticmethod
    async def get_user_roles(user_id: UUID, db: AsyncSession) -> list[UserRoleWithRoleOut]:
        """List all roles assigned to a specific user."""
        result = await db.execute(
            select(UserRole)
            .options(selectinload(UserRole.role))
            .where(UserRole.user_id == user_id)
            .order_by(UserRole.created_at.asc())
        )
        return [
            UserRoleWithRoleOut(
                id=ur.id,
                user_id=ur.user_id,
                role_id=ur.role_id,
                assigned_by=ur.assigned_by,
                created_at=ur.created_at,
                role=RoleBasicOut(
                    id=ur.role.id,
                    name=ur.role.name or ur.role.role_desc or "",
                    created_at=ur.role.created_at,
                ),
            )
            for ur in result.scalars().all()
            if ur.role is not None
        ]

    @staticmethod
    async def assign_role(
        payload: AssignRoleRequest,
        current_user: User,
        db: AsyncSession,
    ) -> UserRoleOut:
        """Assign a single role to a user, replacing any existing role."""
        target_user = await db.get(User, payload.user_id)
        if not target_user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
        role = await db.get(Role, payload.role_id)
        if not role:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found.")

        existing = await db.execute(
            select(UserRole).where(
                UserRole.user_id == payload.user_id,
                UserRole.role_id == payload.role_id,
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Role is already assigned to this user",
            )

        await _check_may_change_roles(db, current_user, payload.user_id, role)

        await db.execute(delete(UserRole).where(UserRole.user_id == payload.user_id))

        ur = UserRole(
            user_id=payload.user_id,
            role_id=payload.role_id,
            assigned_by=current_user.id,
        )
        db.add(ur)

        # raw_app_meta_data.role is kept in sync by the on_user_role_changed DB trigger.
        await db.commit()
        await db.refresh(ur)
        return UserRoleOut(
            id=ur.id,
            user_id=ur.user_id,
            role_id=ur.role_id,
            assigned_by=ur.assigned_by,
            created_at=ur.created_at,
        )

    @staticmethod
    async def revoke_role(payload: AssignRoleRequest, current_user: User, db: AsyncSession) -> CountData:
        """Revoke a role from a user."""
        role = await db.get(Role, payload.role_id)
        if not role:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found.")
        await _check_may_change_roles(db, current_user, payload.user_id, role)
        result = await db.execute(
            delete(UserRole).where(
                UserRole.user_id == payload.user_id,
                UserRole.role_id == payload.role_id,
            )
        )
        await db.commit()
        return CountData(count=result.rowcount or 0)

    @staticmethod
    async def attach_permission(
        role_id: UUID,
        payload: AttachPermissionRequest,
        current_user: User,
        db: AsyncSession,
    ) -> RolePermissionItemOut:
        """Attach a permission to a role."""
        role = await db.get(Role, role_id)
        if not role:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found.")
        await _check_may_edit_role_permissions(db, current_user, role)
        if not await db.get(Permission, payload.permission_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Permission not found.")

        existing = await db.execute(
            select(RolePermission).where(
                RolePermission.role_id == role_id,
                RolePermission.perm_id == payload.permission_id,
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Permission is already assigned to this role",
            )

        rp = RolePermission(role_id=role_id, perm_id=payload.permission_id)
        db.add(rp)
        await db.commit()
        await db.refresh(rp)
        return RolePermissionItemOut(id=rp.id, role_id=rp.role_id, permission_id=rp.perm_id)

    @staticmethod
    async def detach_permission(
        role_id: UUID,
        permission_id: UUID,
        current_user: User,
        db: AsyncSession,
    ) -> CountData:
        """Detach a permission from a role."""
        role = await db.get(Role, role_id)
        if role:
            await _check_may_edit_role_permissions(db, current_user, role)
        result = await db.execute(
            delete(RolePermission).where(
                RolePermission.role_id == role_id,
                RolePermission.perm_id == permission_id,
            )
        )
        await db.commit()
        return CountData(count=result.rowcount or 0)

    @staticmethod
    async def update_profile(db: AsyncSession, user: User, payload: ProfileUpdate) -> UserOut:
        changes = payload.model_dump(exclude_unset=True, exclude_none=True)
        user.raw_user_meta_data = {**(user.raw_user_meta_data or {}), **changes}
        await db.commit()
        await db.refresh(user)
        return _user_out(user, await _resolve_rbac_role(db, user.id))
