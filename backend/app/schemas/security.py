from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.enums import AuditStatus, ModelPermission, UserRole


class RegisterRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=12, max_length=128)
    full_name: str | None = Field(default=None, max_length=120)
    consent_given: bool = True


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class UserRead(BaseModel):
    id: UUID
    email: str
    full_name: str | None = None
    role: UserRole
    is_active: bool
    last_login_at: datetime | None = None
    consent_given_at: datetime | None = None
    data_retention_days: int | None = None
    created_at: datetime


class AuthStatusResponse(BaseModel):
    auth_required: bool
    allow_self_registration: bool
    authenticated: bool
    user: UserRead | None = None


class UserAdminUpdate(BaseModel):
    role: UserRole | None = None
    is_active: bool | None = None


class APIKeyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    scopes: list[str] = Field(default_factory=lambda: ["read", "write"])
    expires_in_days: int | None = Field(default=90, ge=1, le=365)


class APIKeyRead(BaseModel):
    id: UUID
    name: str
    key_prefix: str
    scopes: list[str]
    expires_at: datetime | None = None
    last_used_at: datetime | None = None
    revoked_at: datetime | None = None
    created_at: datetime


class APIKeyCreated(APIKeyRead):
    secret_key: str


class ModelAccessGrant(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    permission: ModelPermission = ModelPermission.VIEWER


class ModelAccessRead(BaseModel):
    id: UUID
    model_id: UUID
    user_id: UUID
    user_email: str
    permission: ModelPermission
    created_at: datetime


class AuditLogRead(BaseModel):
    id: UUID
    user_id: UUID | None = None
    actor_label: str | None = None
    action: str
    resource_type: str | None = None
    resource_id: str | None = None
    status: AuditStatus
    ip_address: str | None = None
    details: dict[str, Any]
    created_at: datetime


class PrivacyPreferencesUpdate(BaseModel):
    consent_given: bool | None = None
    data_retention_days: int | None = Field(default=None, ge=1, le=3650)


class PrivacyExportResponse(BaseModel):
    exported_at: datetime
    user: UserRead
    owned_models: list[dict[str, Any]]
    api_keys: list[APIKeyRead]
    recent_audit_logs: list[AuditLogRead]
