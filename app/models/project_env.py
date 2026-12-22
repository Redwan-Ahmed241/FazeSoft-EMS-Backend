"""
app/models/project_env.py — SQLAlchemy ORM model for per-project environment variables.
"""
from sqlalchemy import Column, DateTime, ForeignKey, Text, func
from sqlalchemy.dialects.postgresql import UUID

from app.core.database import Base


class ProjectEnv(Base):
    __tablename__ = "project_env"

    project_id = Column(
        UUID(as_uuid=True),
        ForeignKey("project.project_id", ondelete="CASCADE"),
        primary_key=True,
    )
    content = Column(Text, nullable=False, server_default="")
    updated_by = Column(
        UUID(as_uuid=True),
        ForeignKey("auth.users.id", ondelete="SET NULL"),
        nullable=True,
    )
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
