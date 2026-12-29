"""
app/models/password_reset_otp.py — SQLAlchemy ORM model for hashed one-time passcodes (OTP)
used for password reset and passwordless/OAuth account deletion verification.
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID

from app.core.database import Base


class PasswordResetOTP(Base):
    __tablename__ = "password_reset_otps"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("auth.users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    email = Column(String(255), nullable=False, index=True)
    purpose = Column(
        String(50),
        nullable=False,
        default="password_reset",
        server_default="password_reset",
    )
    otp_hash = Column(String(255), nullable=False)
    attempts = Column(Integer, nullable=False, default=0, server_default="0")
    is_used = Column(Boolean, nullable=False, default=False, server_default="false")
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=False,
    )
