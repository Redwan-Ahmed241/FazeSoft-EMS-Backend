"""
app/schemas/user.py — Pydantic schemas for User & Auth.
"""
from datetime import datetime
from typing import List, Literal, Optional
from uuid import UUID
from pydantic import AliasChoices, BaseModel, ConfigDict, EmailStr, Field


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


class PermissionOut(BaseModel):
    id: UUID
    name: str
    created_at: Optional[datetime] = None


class RolePermissionOut(BaseModel):
    id: UUID
    role_id: UUID
    permission_id: UUID
    permission: PermissionOut


class RoleWithPermissionsOut(BaseModel):
    id: UUID
    name: str
    created_at: Optional[datetime] = None
    role_permissions: List[RolePermissionOut] = []


class RolesListResponse(BaseModel):
    success: bool = True
    message: str = "OK"
    data: List[RoleWithPermissionsOut]


class RoleSingleResponse(BaseModel):
    success: bool = True
    message: str = "OK"
    data: RoleWithPermissionsOut


class RoleBasicOut(BaseModel):
    id: UUID
    name: str
    created_at: Optional[datetime] = None


class UserRoleOut(BaseModel):
    id: UUID
    user_id: UUID
    role_id: UUID
    assigned_by: Optional[UUID] = None
    created_at: datetime


class UserRoleWithRoleOut(UserRoleOut):
    role: RoleBasicOut


class UserRolesListResponse(BaseModel):
    success: bool = True
    message: str = "OK"
    data: List[UserRoleWithRoleOut]


class AssignRoleRequest(BaseModel):
    userId: UUID = Field(validation_alias=AliasChoices("userId", "user_id"))
    roleId: UUID = Field(validation_alias=AliasChoices("roleId", "role_id"))


class AssignRoleResponse(BaseModel):
    success: bool = True
    message: str = "OK"
    data: UserRoleOut


class CountData(BaseModel):
    count: int


class CountResponse(BaseModel):
    success: bool = True
    message: str = "OK"
    data: CountData


class AttachPermissionRequest(BaseModel):
    permissionId: UUID = Field(validation_alias=AliasChoices("permissionId", "permission_id"))


class RolePermissionItemOut(BaseModel):
    id: UUID
    role_id: UUID
    permission_id: UUID


class AttachPermissionResponse(BaseModel):
    success: bool = True
    message: str = "OK"
    data: RolePermissionItemOut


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
