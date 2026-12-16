"""Append-only audit trail. Records who did what, never request bodies or dataset values."""

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import AuditEvent

logger = logging.getLogger(__name__)


def record(
    db: Session,
    action: str,
    *,
    user_id=None,
    email: str | None = None,
    resource: str | None = None,
    outcome: str = "ok",
    ip: str | None = None,
    detail: dict[str, Any] | None = None,
) -> None:
    """Best effort: an audit failure is logged but never breaks the request."""
    try:
        db.add(
            AuditEvent(
                user_id=user_id,
                email=email,
                action=action[:64],
                resource=(resource or None) and resource[:255],
                outcome=outcome,
                ip=ip,
                detail=detail or {},
            )
        )
        db.commit()
    except Exception:  # noqa: BLE001
        db.rollback()
        logger.exception("Could not write audit event %s", action)


def purge_old(db: Session) -> int:
    cutoff = datetime.now(UTC) - timedelta(days=settings.audit_retention_days)
    result = db.execute(delete(AuditEvent).where(AuditEvent.at < cutoff))
    db.commit()
    return result.rowcount or 0


def anonymise_user(db: Session, user_id) -> None:
    """Right to erasure: keep the event, drop the identity."""
    db.execute(
        update(AuditEvent)
        .where(AuditEvent.user_id == user_id)
        .values(email="deleted-user", user_id=None, ip=None)
    )
