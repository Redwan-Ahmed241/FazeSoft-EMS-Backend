"""
app/services/auth_service.py — Business logic for authentication & user management.
"""
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID
from fastapi import BackgroundTasks, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import case, select, delete, update, func

logger = logging.getLogger("hiremate.auth")

from app.core.database import AsyncSessionLocal
from app.models.user import User
from app.models.password_reset_otp import PasswordResetOTP
from app.models.role_permission import Role, UserRole, Permission, RolePermission
from app.schemas.user import (
    UserCreate,
    UserLogin,
    UserOut,
    Token,
    EmployeeCreate,
    ProfileUpdate,
    MessageResponse,
    ForgotPasswordRequest,
    VerifyOTPRequest,
    VerifyOTPResponse,
    ResetPasswordRequest,
    DeleteAccountRequest,
)
from app.core.auth import (
    ADMIN_ROLES,
    get_password_hash,
    verify_password,
    create_access_token,
    password_fingerprint,
    create_password_reset_token,
    verify_password_reset_token,
)
from app.services.email_service import EmailService

OTP_EXPIRY_MINUTES = 10
OTP_MAX_ATTEMPTS = 5
OTP_COOLDOWN_SECONDS = 60
RESET_TOKEN_EXPIRY_MINUTES = 10
OTP_PURPOSE_PASSWORD_RESET = "password_reset"
OTP_PURPOSE_ACCOUNT_DELETION = "account_deletion"

# One message for every password-reset code failure, so answers do not show
# whether an account or a pending code exists.
GENERIC_OTP_ERROR = "Invalid or expired code. Please request a new one."
DELETED_EMAIL_DOMAIN = "deleted.invalid"


async def _deliver_reset_otp(email: str, name: Optional[str], otp: str, otp_id: UUID) -> None:
    """Send the reset code after the response is sent; drop the code if it could not be delivered."""
    sent = await EmailService.send_password_reset_otp_email(
        recipient_email=email,
        recipient_name=name or "Team Member",
        otp=otp,
        expiry_minutes=OTP_EXPIRY_MINUTES,
    )
    if not sent:
        logger.error("Failed to send password reset OTP email (otp_id=%s)", otp_id)
        async with AsyncSessionLocal() as session:
            await session.execute(delete(PasswordResetOTP).where(PasswordResetOTP.id == otp_id))
            await session.commit()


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


def _same_email(email: str):
    """Match an address whatever its case, so case variants count as one account."""
    return func.lower(User.email) == email.strip().lower()


async def _ensure_another_admin(db: AsyncSession, user_id: UUID) -> None:
    """Refuse to remove the only active admin. Locks admin rows so two cannot leave at once."""
    result = await db.execute(
        select(User.id)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .where(
            func.lower(Role.name).in_(ADMIN_ROLES),
            User.deleted_at.is_(None),
            User.banned_until.is_(None),
        )
        .order_by(User.id)
        .with_for_update(of=User)
    )
    if not any(str(admin_id) != str(user_id) for admin_id in result.scalars().all()):
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You are the only admin. Give another account an admin role before deleting this one.",
        )


async def _issue_otp(
    db: AsyncSession, user: User, purpose: str
) -> Optional[tuple[str, UUID]]:
    """
    Enforce a per-(user_id, purpose) cooldown, invalidate prior unused OTPs,
    store a new hashed 6-digit OTP, and return (plaintext, otp_id) — or None
    when silently throttled for password_reset.
    """
    now = datetime.now(timezone.utc)
    # Lock the user row so two concurrent requests cannot both pass the cooldown.
    await db.execute(select(User.id).where(User.id == user.id).with_for_update())
    latest_result = await db.execute(
        select(PasswordResetOTP.created_at)
        .where(
            PasswordResetOTP.user_id == user.id,
            PasswordResetOTP.purpose == purpose,
        )
        .order_by(PasswordResetOTP.created_at.desc())
        .limit(1)
    )
    latest_created_at = latest_result.scalar_one_or_none()
    if latest_created_at is not None:
        if latest_created_at.tzinfo is None:
            latest_created_at = latest_created_at.replace(tzinfo=timezone.utc)
        if (now - latest_created_at) < timedelta(seconds=OTP_COOLDOWN_SECONDS):
            if purpose == OTP_PURPOSE_ACCOUNT_DELETION:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Please wait before requesting another code.",
                )
            return None

    await db.execute(
        update(PasswordResetOTP)
        .where(
            PasswordResetOTP.user_id == user.id,
            PasswordResetOTP.purpose == purpose,
            PasswordResetOTP.is_used.is_(False),
        )
        .values(is_used=True)
    )
    otp = f"{secrets.randbelow(1_000_000):06d}"
    otp_record = PasswordResetOTP(
        user_id=user.id,
        email=user.email.strip().lower(),
        purpose=purpose,
        otp_hash=get_password_hash(otp),
        attempts=0,
        is_used=False,
        expires_at=now + timedelta(minutes=OTP_EXPIRY_MINUTES),
    )
    db.add(otp_record)
    await db.commit()
    return otp, otp_record.id


async def _verify_latest_otp(
    db: AsyncSession,
    *,
    purpose: str,
    otp: str,
    email: Optional[str] = None,
    user_id: Optional[UUID] = None,
) -> PasswordResetOTP:
    """Validate the latest unused OTP for a user or email with expiry and retry lockout."""
    stmt = select(PasswordResetOTP).where(
        PasswordResetOTP.purpose == purpose,
        PasswordResetOTP.is_used.is_(False),
    )
    if user_id is not None:
        stmt = stmt.where(PasswordResetOTP.user_id == user_id)
    elif email is not None:
        stmt = stmt.where(func.lower(PasswordResetOTP.email) == email.strip().lower())
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired OTP.",
        )

    stmt = stmt.order_by(PasswordResetOTP.created_at.desc()).limit(1)
    result = await db.execute(stmt)
    otp_record = result.scalar_one_or_none()

    if not otp_record:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired OTP.",
        )

    now = datetime.now(timezone.utc)
    if otp_record.expires_at < now:
        otp_record.is_used = True
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP has expired. Please request a new code.",
        )

    if otp_record.attempts >= OTP_MAX_ATTEMPTS:
        otp_record.is_used = True
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Maximum verification attempts exceeded. Please request a new code.",
        )

    if not verify_password(otp, otp_record.otp_hash):
        inc_result = await db.execute(
            update(PasswordResetOTP)
            .where(
                PasswordResetOTP.id == otp_record.id,
                PasswordResetOTP.is_used.is_(False),
                PasswordResetOTP.attempts < OTP_MAX_ATTEMPTS,
            )
            .values(
                attempts=PasswordResetOTP.attempts + 1,
                is_used=case(
                    (PasswordResetOTP.attempts + 1 >= OTP_MAX_ATTEMPTS, True),
                    else_=False,
                ),
            )
            .returning(PasswordResetOTP.attempts, PasswordResetOTP.is_used)
        )
        row = inc_result.first()
        await db.commit()
        if row is None or row[1] or row[0] >= OTP_MAX_ATTEMPTS:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Maximum verification attempts exceeded. Please request a new code.",
            )
        remaining = OTP_MAX_ATTEMPTS - row[0]
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid OTP. {remaining} attempt(s) remaining.",
        )

    return otp_record


class AuthService:
    @staticmethod
    async def signup(db: AsyncSession, payload: UserCreate) -> Token:
        result = await db.execute(select(User).where(_same_email(payload.email)).limit(1))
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
        token = create_access_token(
            data={"sub": str(user.id), "pwv": password_fingerprint(user.encrypted_password)}
        )
        return Token(access_token=token, user=_user_out(user, role))

    @staticmethod
    async def login(db: AsyncSession, payload: UserLogin) -> Token:
        result = await db.execute(select(User).where(User.email == payload.email))
        user = result.scalar_one_or_none()

        if not user or not user.hashed_password or not verify_password(payload.password, user.hashed_password):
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
        token = create_access_token(
            data={"sub": str(user.id), "pwv": password_fingerprint(user.encrypted_password)}
        )
        return Token(access_token=token, user=_user_out(user, role))

    @staticmethod
    async def create_employee(db: AsyncSession, payload: EmployeeCreate) -> UserOut:
        result = await db.execute(select(User).where(_same_email(payload.email)).limit(1))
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
        # DB trigger (scripts/setup_role_sync_trigger.py) — nothing here writes it.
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
    async def get_all_users(db: AsyncSession) -> list[UserOut]:
        result = await db.execute(
            select(User)
            .where(User.deleted_at.is_(None), User.banned_until.is_(None))
            .order_by(User.created_at.desc())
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
    async def change_user_role(
        target_user_id: UUID,
        role_name: str,
        current_user: User,
        db: AsyncSession,
    ) -> UserOut:
        # Business rule 3: A user cannot change their own role
        if current_user.id == target_user_id or str(current_user.id) == str(target_user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot change your own role.",
            )

        # Fetch target user -> 404 if not found
        result = await db.execute(
            select(User).where(
                User.id == target_user_id,
                User.deleted_at.is_(None),
                User.banned_until.is_(None),
            )
        )
        target_user = result.scalar_one_or_none()
        if not target_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Target user not found.",
            )

        # Check target is not CTO -> 403
        target_role_info = await _resolve_rbac_role(db, target_user.id)
        target_role_name = target_role_info[1]
        if target_role_name and target_role_name.strip().upper() == "CTO":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot change role of a CTO.",
            )

        # Fetch role by role_name -> 404 if not found
        clean_role_name = role_name.strip()
        role_result = await db.execute(
            select(Role).where(
                (Role.name == clean_role_name) | (Role.role_desc == clean_role_name)
            )
        )
        new_role = role_result.scalars().first()
        if not new_role:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Role '{clean_role_name}' not found.",
            )

        # Only an admin may grant an admin-level role (HR with change_role must not mint a CTO).
        if (new_role.name or "").strip().lower() in ADMIN_ROLES and not (
            getattr(current_user, "role_names", frozenset()) & ADMIN_ROLES
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only an admin can grant this role.",
            )

        # Delete existing row from user_role where user_id = target_user_id
        await db.execute(
            delete(UserRole).where(UserRole.user_id == target_user_id)
        )

        # Insert new row into user_role (user_id, role_id)
        new_user_role = UserRole(user_id=target_user_id, role_id=new_role.id)
        db.add(new_user_role)

        # Commit in single transaction
        await db.commit()
        await db.refresh(target_user)

        # Return updated UserOut
        updated_role_info = await _resolve_rbac_role(db, target_user.id)
        return _user_out(target_user, updated_role_info)

    @staticmethod
    async def update_profile(db: AsyncSession, user: User, payload: ProfileUpdate) -> UserOut:
        changes = payload.model_dump(exclude_unset=True, exclude_none=True)
        user.raw_user_meta_data = {**(user.raw_user_meta_data or {}), **changes}
        await db.commit()
        await db.refresh(user)
        return _user_out(user, await _resolve_rbac_role(db, user.id))

    @staticmethod
    async def forgot_password(
        db: AsyncSession,
        payload: ForgotPasswordRequest,
        background_tasks: BackgroundTasks,
    ) -> MessageResponse:
        """
        Issue a 6-digit password reset OTP for an active account matching the email.
        Always returns a generic message, and does the same amount of work for
        unknown addresses, so neither the text nor the response time shows whether
        an account exists. The email is sent after the response.
        """
        generic_response = MessageResponse(
            message="If an account with that email exists, a verification code has been sent."
        )
        normalized_email = payload.email.strip().lower()
        result = await db.execute(
            select(User)
            .where(
                func.lower(User.email) == normalized_email,
                User.deleted_at.is_(None),
                User.banned_until.is_(None),
            )
            # Older data may hold case variants: the address as typed wins, then the oldest.
            .order_by((User.email == payload.email.strip()).desc(), User.created_at)
            .limit(1)
        )
        user = result.scalar_one_or_none()
        if not user:
            get_password_hash("000000")  # same hashing cost as issuing a real code
            return generic_response

        issued = await _issue_otp(db, user, OTP_PURPOSE_PASSWORD_RESET)
        if issued is None:
            get_password_hash("000000")  # a throttled request must not answer faster
            return generic_response
        otp, otp_id = issued
        background_tasks.add_task(
            _deliver_reset_otp, user.email, user.full_name, otp, otp_id
        )
        return generic_response

    @staticmethod
    async def verify_otp(
        db: AsyncSession, payload: VerifyOTPRequest
    ) -> VerifyOTPResponse:
        """
        Verify a 6-digit password reset OTP and issue a short-lived signed reset token.
        Leaves the OTP unused until reset_password consumes it so the reset token is single-use.
        """
        try:
            otp_record = await _verify_latest_otp(
                db,
                purpose=OTP_PURPOSE_PASSWORD_RESET,
                otp=payload.otp,
                email=payload.email,
            )
        except HTTPException:
            # Attempt counts are already saved; the caller only learns "try again".
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=GENERIC_OTP_ERROR)

        # Ensure the associated user is still active before issuing a reset token
        user_result = await db.execute(
            select(User).where(
                User.id == otp_record.user_id,
                User.deleted_at.is_(None),
                User.banned_until.is_(None),
            )
        )
        user = user_result.scalar_one_or_none()
        if not user:
            otp_record.is_used = True
            await db.commit()
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=GENERIC_OTP_ERROR)

        reset_token = create_password_reset_token(
            user_id=str(otp_record.user_id),
            email=otp_record.email,
            otp_id=str(otp_record.id),
            expires_minutes=RESET_TOKEN_EXPIRY_MINUTES,
        )
        return VerifyOTPResponse(
            message="OTP verified successfully. You may now reset your password.",
            reset_token=reset_token,
            expires_in_minutes=RESET_TOKEN_EXPIRY_MINUTES,
        )

    @staticmethod
    async def reset_password(
        db: AsyncSession, payload: ResetPasswordRequest
    ) -> MessageResponse:
        """Reset a user's password using a valid, single-use password reset token."""
        token_payload = verify_password_reset_token(payload.reset_token)
        normalized_email = payload.email.strip().lower()
        if token_payload["email"].strip().lower() != normalized_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Reset token does not match the provided email.",
            )

        try:
            otp_uuid = UUID(token_payload["otp_id"])
            user_uuid = UUID(token_payload["sub"])
        except (ValueError, TypeError):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired reset token.",
            )

        consume_result = await db.execute(
            update(PasswordResetOTP)
            .where(
                PasswordResetOTP.id == otp_uuid,
                PasswordResetOTP.user_id == user_uuid,
                PasswordResetOTP.purpose == OTP_PURPOSE_PASSWORD_RESET,
                PasswordResetOTP.is_used.is_(False),
                PasswordResetOTP.expires_at > datetime.now(timezone.utc),
            )
            .values(is_used=True)
        )
        if (consume_result.rowcount or 0) == 0:
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Reset token or code has expired, already been used, or is invalid.",
            )

        user_result = await db.execute(
            select(User).where(
                User.id == user_uuid,
                User.deleted_at.is_(None),
                User.banned_until.is_(None),
            )
        )
        user = user_result.scalar_one_or_none()
        if not user:
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User account not found or inactive.",
            )

        user.encrypted_password = get_password_hash(payload.new_password)
        await db.execute(
            update(PasswordResetOTP)
            .where(
                PasswordResetOTP.user_id == user.id,
                PasswordResetOTP.purpose == OTP_PURPOSE_PASSWORD_RESET,
                PasswordResetOTP.is_used.is_(False),
            )
            .values(is_used=True)
        )
        await db.commit()

        return MessageResponse(message="Password has been reset successfully.")

    @staticmethod
    async def request_delete_account_otp(
        db: AsyncSession, current_user: User
    ) -> MessageResponse:
        """Issue a 6-digit OTP email for confirming account deletion (for passwordless/OAuth users)."""
        otp, otp_id = await _issue_otp(db, current_user, OTP_PURPOSE_ACCOUNT_DELETION)
        sent = await EmailService.send_account_deletion_otp_email(
            recipient_email=current_user.email,
            recipient_name=current_user.full_name or "Team Member",
            otp=otp,
            expiry_minutes=OTP_EXPIRY_MINUTES,
        )
        if not sent:
            logger.error("Failed to send account deletion OTP email (user_id=%s)", current_user.id)
            await db.execute(
                delete(PasswordResetOTP).where(PasswordResetOTP.id == otp_id)
            )
            await db.commit()
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Failed to send verification code email. Please try again later.",
            )
        return MessageResponse(
            message="A verification code has been sent to your email address to confirm account deletion."
        )

    @staticmethod
    async def delete_me(
        db: AsyncSession, current_user: User, payload: DeleteAccountRequest
    ) -> MessageResponse:
        """
        Soft-delete the authenticated user's account after confirming password
        (or email OTP for passwordless/OAuth accounts), then send a confirmation email.
        """
        if current_user.hashed_password:
            if not payload.password:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Password confirmation is required to delete your account.",
                )
            if not verify_password(payload.password, current_user.hashed_password):
                # Not 401: clients treat 401 as an expired session and sign the user out.
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Incorrect password.",
                )
        else:
            if not payload.otp:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Email OTP confirmation is required to delete your account. Request one via POST /api/v1/auth/me/delete-otp.",
                )
            otp_record = await _verify_latest_otp(
                db,
                purpose=OTP_PURPOSE_ACCOUNT_DELETION,
                otp=payload.otp,
                user_id=current_user.id,
            )
            consume_result = await db.execute(
                update(PasswordResetOTP)
                .where(
                    PasswordResetOTP.id == otp_record.id,
                    PasswordResetOTP.user_id == current_user.id,
                    PasswordResetOTP.purpose == OTP_PURPOSE_ACCOUNT_DELETION,
                    PasswordResetOTP.is_used.is_(False),
                )
                .values(is_used=True)
            )
            if (consume_result.rowcount or 0) == 0:
                await db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid or expired OTP.",
                )

        if getattr(current_user, "role_names", frozenset()) & ADMIN_ROLES:
            await _ensure_another_admin(db, current_user.id)

        original_email = current_user.email
        original_name = current_user.full_name or "Team Member"
        current_user.deleted_at = datetime.now(timezone.utc)
        # Keep the old address where only the server can write, so an admin can restore the account.
        current_user.raw_app_meta_data = {
            **(current_user.raw_app_meta_data or {}),
            "deleted_email": original_email,
        }
        # Free the address so the person can register again later.
        current_user.email = f"deleted-{current_user.id}@{DELETED_EMAIL_DOMAIN}"
        await db.execute(
            update(PasswordResetOTP)
            .where(
                PasswordResetOTP.user_id == current_user.id,
                PasswordResetOTP.is_used.is_(False),
            )
            .values(is_used=True)
        )
        await db.commit()

        await EmailService.send_account_deleted_email(
            recipient_email=original_email,
            recipient_name=original_name,
        )
        return MessageResponse(message="Your account has been deleted successfully.")
