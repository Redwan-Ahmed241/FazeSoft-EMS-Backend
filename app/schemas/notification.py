"""
app/schemas/notification.py — Pydantic schemas for Notification.
"""
from datetime import datetime
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field, ConfigDict


class NotificationCreate(BaseModel):
    # Give one of the two. The server resolves an email to its account.
    user_id: Optional[UUID] = None
    user_email: Optional[EmailStr] = None
    title: str = Field(min_length=1)
    message: str = Field(min_length=1)
    type: str = "info"


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: UUID
    title: str
    message: str
    type: str
    is_read: bool
    created_at: datetime


class NotificationUpdate(BaseModel):
    is_read: bool
