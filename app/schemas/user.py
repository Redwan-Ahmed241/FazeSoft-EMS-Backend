"""
app/schemas/user.py — Pydantic schemas for User & Auth.
"""
from datetime import datetime
from typing import Literal, Optional
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field, ConfigDict


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, description="Minimum 6 characters")
    full_name: Optional[str] = None


class EmployeeCreate(BaseModel):
    """Payload for creating an employee login account (used by HR/Admin)."""
    email: EmailStr
    password: str = Field(min_length=6, description="Minimum 6 characters")
    full_name: Optional[str] = None
    job_title: Optional[str] = None
    department: Optional[str] = None
    employment_status: Optional[str] = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: EmailStr
    full_name: Optional[str] = None
    role: str
    role_name: Optional[str] = None
    role_desc: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    job_title: Optional[str] = None
    bio: Optional[str] = None
    avatar: Optional[str] = None
    skills: Optional[str] = None
    department: Optional[str] = None
    employment_status: Optional[str] = None
    is_active: bool
    created_at: datetime
    permissions: list[str] = []


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ProfileUpdate(BaseModel):
    """Fields a user may change on their own account. Role is not one of them."""
    full_name: Optional[str] = Field(default=None, max_length=200)
    phone: Optional[str] = Field(default=None, max_length=50)
    location: Optional[str] = Field(default=None, max_length=200)
    job_title: Optional[str] = Field(default=None, max_length=200)
    bio: Optional[str] = Field(default=None, max_length=2000)
    skills: Optional[str] = Field(default=None, max_length=2000)


class RoleUpdate(BaseModel):
    role: Literal["admin", "hr", "employee", "candidate"]


class RoleChangeRequest(BaseModel):
    role_name: str


class MessageResponse(BaseModel):
    message: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class VerifyOTPRequest(BaseModel):
    email: EmailStr
    otp: str = Field(
        min_length=6,
        max_length=6,
        pattern=r"^\d{6}$",
        description="6-digit numeric verification code",
    )


class VerifyOTPResponse(BaseModel):
    message: str
    reset_token: str
    expires_in_minutes: int = 10


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    reset_token: str = Field(min_length=1)
    new_password: str = Field(min_length=6, description="Minimum 6 characters")


class DeleteAccountRequest(BaseModel):
    password: Optional[str] = Field(
        default=None,
        description="Required for password-based accounts",
    )
    otp: Optional[str] = Field(
        default=None,
        min_length=6,
        max_length=6,
        pattern=r"^\d{6}$",
        description="Required for passwordless/OAuth accounts",
    )
