"""
app/schemas/task.py — Pydantic schemas for Task.
"""
from datetime import datetime, date
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.task import TaskPriority, TaskStatus


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: str = Field(..., min_length=1)
    priority: TaskPriority = Field(default=TaskPriority.Medium)
    team_id: Optional[UUID] = None
    assigned_to: Optional[List[UUID]] = Field(default_factory=list)
    deadline: date


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = Field(default=None, min_length=1)
    status: Optional[TaskStatus] = None
    priority: Optional[TaskPriority] = None
    team_id: Optional[UUID] = None
    assigned_to: Optional[List[UUID]] = None
    deadline: Optional[date] = None


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    task_id: UUID
    title: str
    description: str
    status: TaskStatus
    priority: TaskPriority
    project_id: UUID
    team_id: Optional[UUID] = None
    assigned_to: List[UUID]
    assigned_by: UUID
    deadline: date
    created_at: datetime
    updated_at: datetime
