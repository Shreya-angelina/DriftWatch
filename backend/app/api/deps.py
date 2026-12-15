"""Authentication, CSRF verification, RBAC, and per-model authorization dependencies."""

from __future__ import annotations

import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import Depends, Header, Query, Request
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import Unauthorized
from app.core.security import ForbiddenError, decode_token, hash_token
from app.db.session import get_db
from app.models.enums import AuditStatus, ModelPermission, ModelVisibility, UserRole
from app.models.ml_model import MLModel
from app.models.security import APIKey, ModelAccess, User
from app.services import audit as audit_service

ACCESS_COOKIE_NAME = "dw_access_token"
REFRESH_COOKIE_NAME = "dw_refresh_token"
CSRF_COOKIE_NAME = "dw_csrf_token"
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


@dataclass(frozen=True)
class Principal:
    user: User | None
    auth_method: str
    scopes: frozenset[str]

    @property
    def is_admin(self) -> bool:
        if self.auth_method in ("disabled", "legacy_api_key"):
            return True
        return self.user is not None and self.user.role == UserRole.ADMIN and "admin" in self.scopes

    @property
    def can_write(self) -> bool:
        if self.auth_method in ("disabled", "legacy_api_key"):
            return True
        if self.user is None or self.user.role == UserRole.VIEWER:
            return False
        return "write" in self.scopes or "admin" in self.scopes


def _role_scopes(role: UserRole) -> frozenset[str]:
    if role == UserRole.ADMIN:
        return frozenset({"read", "write", "admin"})
    if role == UserRole.EDITOR:
        return frozenset({"read", "write"})
    return frozenset({"read"})


def _verify_csrf(request: Request) -> None:
    if request.method in _SAFE_METHODS:
        return
    cookie_csrf = request.cookies.get(CSRF_COOKIE_NAME, "")
    header_csrf = request.headers.get("x-csrf-token", "")
    if not cookie_csrf or not header_csrf:
        raise ForbiddenError("Missing CSRF token.")
    if not secrets.compare_digest(cookie_csrf.encode("utf-8"), header_csrf.encode("utf-8")):
        raise ForbiddenError("Invalid CSRF token.")


def get_current_principal(
    request: Request,
    db: Session = Depends(get_db),
    x_api_key: str | None = Header(default=None),
    api_key: str | None = Query(default=None, include_in_schema=False),
    authorization: str | None = Header(default=None),
) -> Principal:
    """Authenticate via legacy API key, user API key, Bearer JWT, or HttpOnly cookie + CSRF."""
    supplied_key = x_api_key or api_key

    # 1. Legacy global API_KEY (constant-time compare)
    if settings.api_key and supplied_key:
        if secrets.compare_digest(supplied_key.encode("utf-8"), settings.api_key.encode("utf-8")):
            return Principal(
                user=None,
                auth_method="legacy_api_key",
                scopes=frozenset({"read", "write", "admin"}),
            )

    # 2. User-scoped API key (dw_live_...)
    if supplied_key and supplied_key.startswith("dw_live_"):
        record = db.scalar(select(APIKey).where(APIKey.key_hash == hash_token(supplied_key)))
        now = datetime.now(UTC)
        if (
            record is None
            or record.revoked_at is not None
            or (record.expires_at is not None and record.expires_at <= now)
        ):
            raise Unauthorized("Invalid or expired API key.")
        user = db.get(User, record.user_id)
        if user is None or not user.is_active:
            raise Unauthorized("API key owner is inactive.")
        record.last_used_at = now
        db.commit()
        return Principal(user=user, auth_method="api_key", scopes=frozenset(record.scopes))

    # 3. Authorization: Bearer <jwt>
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
        payload = decode_token(token, expected_type="access")
        user = db.get(User, uuid.UUID(payload["sub"]))
        if user is None or not user.is_active:
            raise Unauthorized("User account is inactive.")
        return Principal(user=user, auth_method="bearer", scopes=_role_scopes(user.role))

    # 4. HttpOnly cookie + CSRF double-submit check on mutations
    cookie_token = request.cookies.get(ACCESS_COOKIE_NAME)
    if cookie_token:
        _verify_csrf(request)
        payload = decode_token(cookie_token, expected_type="access")
        user = db.get(User, uuid.UUID(payload["sub"]))
        if user is None or not user.is_active:
            raise Unauthorized("User account is inactive.")
        return Principal(user=user, auth_method="cookie", scopes=_role_scopes(user.role))

    # 5. Unauthenticated fallback
    if settings.api_key:
        raise Unauthorized("Missing or invalid API key.")
    if settings.auth_required:
        raise Unauthorized("Authentication required.")
    return Principal(
        user=None, auth_method="disabled", scopes=frozenset({"read", "write", "admin"})
    )


def require_api_key(principal: Principal = Depends(get_current_principal)) -> Principal:
    """Router-level authentication dependency."""
    return principal


def require_user(principal: Principal = Depends(get_current_principal)) -> User:
    if principal.user is None:
        raise Unauthorized("User authentication is required for this endpoint.")
    return principal.user


def require_admin(
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_principal),
) -> Principal:
    if not principal.is_admin:
        audit_service.log_event(
            db,
            action="access.denied",
            user=principal.user,
            status=AuditStatus.DENIED,
            request=request,
            details={"required_role": "admin"},
        )
        raise ForbiddenError("Administrator privileges required.")
    return principal


def require_writer(
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_principal),
) -> Principal:
    if not principal.can_write:
        audit_service.log_event(
            db,
            action="access.denied",
            user=principal.user,
            status=AuditStatus.DENIED,
            request=request,
            details={"required_scope": "write"},
        )
        raise ForbiddenError("Write permission required.")
    return principal


def authorize_model(
    db: Session,
    model: MLModel,
    principal: Principal,
    *,
    write: bool = False,
    request: Request | None = None,
) -> MLModel:
    """Enforce ownership, visibility, and explicit ModelAccess grants."""
    if principal.is_admin or principal.auth_method in ("disabled", "legacy_api_key"):
        return model

    assert principal.user is not None
    uid = principal.user.id

    if write:
        if not principal.can_write:
            audit_service.log_event(
                db,
                action="access.denied",
                user=principal.user,
                resource_type="model",
                resource_id=model.id,
                status=AuditStatus.DENIED,
                request=request,
            )
            raise ForbiddenError("You do not have permission to modify this model.")

        if model.owner_id == uid:
            return model

        grant = db.scalar(
            select(ModelAccess).where(
                ModelAccess.model_id == model.id,
                ModelAccess.user_id == uid,
                ModelAccess.permission == ModelPermission.EDITOR,
            )
        )
        if grant is not None or (
            model.owner_id is None and model.visibility == ModelVisibility.TEAM
        ):
            return model

        audit_service.log_event(
            db,
            action="access.denied",
            user=principal.user,
            resource_type="model",
            resource_id=model.id,
            status=AuditStatus.DENIED,
            request=request,
        )
        raise ForbiddenError("You do not have permission to modify this model.")

    # Read access
    if model.owner_id == uid or model.visibility in (
        ModelVisibility.TEAM,
        ModelVisibility.PUBLIC,
    ):
        return model

    grant = db.scalar(
        select(ModelAccess).where(ModelAccess.model_id == model.id, ModelAccess.user_id == uid)
    )
    if grant is not None:
        return model

    audit_service.log_event(
        db,
        action="access.denied",
        user=principal.user,
        resource_type="model",
        resource_id=model.id,
        status=AuditStatus.DENIED,
        request=request,
    )
    raise ForbiddenError("You do not have permission to view this model.")


def model_visibility_clause(principal: Principal):
    """SQLAlchemy WHERE clause filtering MLModel rows visible to the principal."""
    if principal.is_admin or principal.auth_method in ("disabled", "legacy_api_key"):
        return None
    assert principal.user is not None
    uid = principal.user.id
    shared_ids = select(ModelAccess.model_id).where(ModelAccess.user_id == uid)
    return or_(
        MLModel.owner_id == uid,
        MLModel.visibility.in_([ModelVisibility.TEAM, ModelVisibility.PUBLIC]),
        MLModel.id.in_(shared_ids),
    )
