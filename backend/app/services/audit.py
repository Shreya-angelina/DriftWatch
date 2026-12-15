"""Immutable security and data-access audit logging."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import AuditStatus
from app.models.security import AuditLog, User

_REDACTED_KEYS = {"password", "token", "secret", "api_key", "refresh_token", "access_token"}


def _sanitize_details(details: dict[str, Any] | None) -> dict[str, Any]:
    if not details:
        return {}
    clean: dict[str, Any] = {}
    for key, value in details.items():
        if any(bad in key.lower() for bad in _REDACTED_KEYS):
            clean[key] = "[REDACTED]"
        else:
            clean[key] = value
    return clean


def _client_ip(request: Request | None) -> str | None:
    if request is None:
        return None
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    if request.client:
        return request.client.host[:64]
    return None


def log_event(
    db: Session,
    *,
    action: str,
    user: User | None = None,
    actor_label: str | None = None,
    resource_type: str | None = None,
    resource_id: str | uuid.UUID | None = None,
    status: AuditStatus = AuditStatus.SUCCESS,
    request: Request | None = None,
    details: dict[str, Any] | None = None,
    commit: bool = True,
) -> AuditLog:
    label = actor_label or (f"user:{user.id}" if user else None)
    entry = AuditLog(
        user_id=user.id if user else None,
        actor_label=label,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        status=status,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent", "")[:256] if request else None,
        details=_sanitize_details(details),
    )
    db.add(entry)
    if commit:
        db.commit()
    else:
        db.flush()
    return entry


def list_audit_logs(
    db: Session,
    *,
    user_id: uuid.UUID | None = None,
    action: str | None = None,
    resource_type: str | None = None,
    status: AuditStatus | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[AuditLog]:
    stmt = select(AuditLog)
    if user_id is not None:
        stmt = stmt.where(AuditLog.user_id == user_id)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if resource_type:
        stmt = stmt.where(AuditLog.resource_type == resource_type)
    if status is not None:
        stmt = stmt.where(AuditLog.status == status)
    return list(db.scalars(stmt.order_by(AuditLog.created_at.desc()).limit(limit).offset(offset)))
