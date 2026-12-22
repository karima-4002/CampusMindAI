"""Authentication and user profile schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class StudentRegisterRequest(BaseModel):
    """Payload for registering a new student account."""

    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    student_id: str = Field(..., min_length=2, max_length=50)
    department: str | None = Field(default=None, max_length=120)
    semester: str | None = Field(default=None, max_length=50)


class LoginRequest(BaseModel):
    """Payload for student or administrator login."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class UserOut(BaseModel):
    """Public user representation returned to clients."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr
    student_id: str | None = None
    department: str | None = None
    semester: str | None = None
    role: Literal["student", "admin"]
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    """JWT access token and authenticated user profile."""

    access_token: str
    token_type: str = "bearer"
    user: UserOut


class UserProfileUpdate(BaseModel):
    """Fields a student or admin may update on their own profile."""

    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    department: str | None = Field(default=None, max_length=120)
    semester: str | None = Field(default=None, max_length=50)
