"""
app/schemas/project_env.py — Pydantic schemas for ProjectEnv.
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ProjectEnvOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    project_id: UUID
    content: str
    updated_by: Optional[UUID] = None
    updated_at: datetime


class ProjectEnvUpdate(BaseModel):
    content: str
