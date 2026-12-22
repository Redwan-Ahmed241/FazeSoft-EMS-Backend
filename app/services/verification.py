"""
app/services/verification.py — prove that a self-registered user owns the email.
"""
import logging
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import create_access_token, decode_token
from app.core.config import settings
from app.models.user import User
from app.schemas.email import EmailSendRequest
from app.services.email_service import EmailService

logger = logging.getLogger("hiremate.verification")
PURPOSE = "verify-email"


async def send_link(user: User) -> None:
    """Best effort: a mail outage must not break signup or login."""
    token = create_access_token(
        {"sub": str(user.id), "purpose": PURPOSE, "email": user.email},
        expires_delta=timedelta(hours=24),
    )
    link = f"{settings.BACKEND_URL.rstrip('/')}/api/auth/verify?token={token}"
    try:
        result = await EmailService.send_candidate_email(EmailSendRequest(
            to_email=user.email,
            to_name=user.full_name or user.email,
            subject="Verify your email",
            body=("Open this link within 24 hours to verify your email:\n\n"
                  f"{link}\n\nIf you did not create this account, ignore this message."),
        ))
        if not result.success:
            logger.error("Verification email not sent: %s", result.status)
    except Exception:
        logger.exception("Verification email not sent")


async def confirm(db: AsyncSession, token: str) -> None:
    claims = decode_token(token)
    user = await db.get(User, claims.get("sub")) if claims.get("purpose") == PURPOSE else None
    if not user or user.email != claims.get("email"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This link is not valid.")
    if not user.email_confirmed_at:
        user.email_confirmed_at = datetime.now(timezone.utc)
        await db.commit()
