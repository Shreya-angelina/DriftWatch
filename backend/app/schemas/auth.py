import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel

RoleName = Literal["viewer", "editor", "admin"]


class LoginRequest(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=256)


class UserRead(ORMModel):
    id: uuid.UUID
    email: str
    role: RoleName
    is_active: bool
    last_login_at: datetime | None
    created_at: datetime


class SessionInfo(BaseModel):
    auth_required: bool
    user: UserRead | None
    role: RoleName | None
    csrf_token: str | None


class UserCreate(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=256)
    role: RoleName = "viewer"


class UserUpdate(BaseModel):
    role: RoleName | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, max_length=256)


class PasswordChange(BaseModel):
    current_password: str = Field(max_length=256)
    new_password: str = Field(max_length=256)


class AuditRead(ORMModel):
    id: uuid.UUID
    at: datetime
    email: str | None
    action: str
    resource: str | None
    outcome: str
    ip: str | None
