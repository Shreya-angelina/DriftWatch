"""Admin user/audit management and user privacy controls."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    ACCESS_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
    Principal,
    require_admin,
    require_user,
)
from app.core.config import settings
from app.core.errors import NotFoundError, ValidationFailed
from app.db.session import get_db
from app.models.enums import AuditStatus
from app.models.security import User
from app.schemas.security import (
    AuditLogRead,
    PrivacyExportResponse,
    PrivacyPreferencesUpdate,
    UserAdminUpdate,
    UserRead,
)
from app.services import audit as audit_service
from app.services import auth as auth_service

router = APIRouter(tags=["security"])


# ------------------------------------------------------------------ Admin


@router.get("/admin/users", response_model=list[UserRead])
def list_users(
    _: Principal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[UserRead]:
    users = list(db.scalars(select(User).order_by(User.created_at.desc())))
    return [auth_service.user_to_read(u) for u in users]


@router.patch("/admin/users/{user_id}", response_model=UserRead)
def update_user(
    user_id: uuid.UUID,
    payload: UserAdminUpdate,
    request: Request,
    principal: Principal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserRead:
    target = db.get(User, user_id)
    if target is None:
        raise NotFoundError(f"User {user_id} not found.")
    if principal.user and target.id == principal.user.id:
        if payload.is_active is False or (payload.role and payload.role != principal.user.role):
            raise ValidationFailed("Administrators cannot disable or demote their own account.")
    if payload.role is not None:
        target.role = payload.role
    if payload.is_active is not None:
        target.is_active = payload.is_active
    audit_service.log_event(
        db,
        action="admin.user_update",
        user=principal.user,
        resource_type="user",
        resource_id=target.id,
        request=request,
        details=payload.model_dump(exclude_none=True),
        commit=False,
    )
    db.commit()
    db.refresh(target)
    return auth_service.user_to_read(target)


@router.get("/audit-logs", response_model=list[AuditLogRead])
def list_audit_logs(
    user_id: uuid.UUID | None = None,
    action: str | None = None,
    resource_type: str | None = None,
    status_filter: AuditStatus | None = Query(default=None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    _: Principal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[AuditLogRead]:
    logs = audit_service.list_audit_logs(
        db,
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        status=status_filter,
        limit=limit,
        offset=offset,
    )
    return [
        AuditLogRead(
            id=entry.id,
            user_id=entry.user_id,
            actor_label=entry.actor_label,
            action=entry.action,
            resource_type=entry.resource_type,
            resource_id=entry.resource_id,
            status=entry.status,
            ip_address=entry.ip_address,
            details=entry.details,
            created_at=entry.created_at,
        )
        for entry in logs
    ]


# ------------------------------------------------------------------ Privacy Controls


@router.get("/privacy/me/export", response_model=PrivacyExportResponse)
def export_my_data(
    request: Request,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
) -> PrivacyExportResponse:
    return auth_service.export_user_data(db, user, request)


@router.patch("/privacy/me/preferences", response_model=UserRead)
def update_my_privacy(
    payload: PrivacyPreferencesUpdate,
    request: Request,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
) -> UserRead:
    updated = auth_service.update_privacy_preferences(db, user, payload, request)
    return auth_service.user_to_read(updated)


@router.delete("/privacy/me", status_code=status.HTTP_204_NO_CONTENT)
def erase_my_account(
    request: Request,
    response: Response,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
) -> Response:
    auth_service.erase_user_account(db, user, request)
    response.delete_cookie(ACCESS_COOKIE_NAME, path="/")
    response.delete_cookie(REFRESH_COOKIE_NAME, path=f"{settings.api_prefix}/auth")
    response.delete_cookie(CSRF_COOKIE_NAME, path="/")
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
