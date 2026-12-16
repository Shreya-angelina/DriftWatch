"""Hand a retrain request to the external training pipeline.

The pipeline receives a signed webhook and fetches the weighted training set through a
single-use, short-lived link. Nothing here trains a model; DriftWatch only decides *when*.
"""

import hashlib
import hmac
import json
import logging
import time
import uuid
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import security
from app.core.config import settings
from app.core.errors import ConflictError, NotFoundError
from app.models import MLModel, MonitoringBatch, RetrainJob
from app.schemas.mitigation import RetrainPreview
from app.services import mitigation

logger = logging.getLogger(__name__)
MANUAL_MIN_GAP = timedelta(minutes=5)  # stops accidental double-clicks and button mashing


def configured() -> bool:
    return bool(settings.retrain_webhook_url)


def list_jobs(db: Session, model_id: uuid.UUID, limit: int = 20) -> list[RetrainJob]:
    return list(
        db.scalars(
            select(RetrainJob)
            .where(RetrainJob.model_id == model_id)
            .order_by(RetrainJob.created_at.desc())
            .limit(limit)
        )
    )


def _last_sent(db: Session, model_id: uuid.UUID) -> RetrainJob | None:
    return db.scalar(
        select(RetrainJob)
        .where(RetrainJob.model_id == model_id, RetrainJob.status == "sent")
        .order_by(RetrainJob.created_at.desc())
        .limit(1)
    )


def _signature(timestamp: str, body: bytes) -> str:
    key = (settings.retrain_webhook_secret or "").encode()
    return "sha256=" + hmac.new(key, timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()


def trigger(
    db: Session,
    model: MLModel,
    *,
    trigger_kind: str,
    requested_by: str | None,
    batches: int = 3,
    recent_weight: float = 2.0,
    importance: bool = True,
) -> RetrainJob:
    if not configured():
        raise ConflictError("No retrain webhook is configured (set RETRAIN_WEBHOOK_URL).")
    last = _last_sent(db, model.id)
    if last is not None:
        age = datetime.now(UTC) - last.created_at
        floor = (
            timedelta(hours=settings.retrain_cooldown_hours)
            if trigger_kind == "auto"
            else MANUAL_MIN_GAP
        )
        if age < floor:
            raise ConflictError(
                "A retrain was already requested recently for this model. "
                f"Try again in {int((floor - age).total_seconds() // 60) + 1} minute(s)."
            )

    plan = mitigation.build_plan(db, model)
    if plan.batch_id is None:
        raise ConflictError("Upload and analyse at least one batch before requesting a retrain.")
    # Validate now so the job never advertises a dataset that cannot be built.
    _, preview = mitigation.build_retrain_frame(db, model, batches, recent_weight, importance)

    job = RetrainJob(
        model_id=model.id,
        batch_id=plan.batch_id,
        trigger=trigger_kind,
        status="failed",
        requested_by=requested_by,
        options={"batches": batches, "recent_weight": recent_weight, "importance": importance},
    )
    db.add(job)
    db.commit()

    ttl = settings.retrain_link_ttl_minutes * 60
    token = security.sign({"job": str(job.id)}, ttl)
    payload = {
        "event": "retrain.requested",
        "job_id": str(job.id),
        "trigger": trigger_kind,
        "requested_by": requested_by,
        "model": {
            "id": str(model.id),
            "name": model.name,
            "version": model.model_version,
            "task_type": model.task_type.value,
        },
        "batch": {"id": str(plan.batch_id), "name": plan.batch_name, "health": plan.health},
        "urgency": plan.urgency,
        "reasons": [a.title for a in plan.actions if a.priority == 1][:5],
        "dataset": {
            "url": f"{settings.public_base_url.rstrip('/')}{settings.api_prefix}"
            f"/retrain/download?token={token}",
            "format": "csv",
            "rows": preview.total_rows,
            "weight_column": "sample_weight",
            "target_column": preview.target_column,
            "single_use": True,
            "expires_in_seconds": int(ttl),
        },
    }
    body = json.dumps(payload, separators=(",", ":")).encode()
    stamp = str(int(time.time()))
    headers = {
        "Content-Type": "application/json",
        "User-Agent": f"{settings.app_name}/{settings.app_version}",
        "X-DriftWatch-Timestamp": stamp,
        "X-DriftWatch-Signature": _signature(stamp, body),
    }
    try:
        resp = httpx.post(
            settings.retrain_webhook_url,  # type: ignore[arg-type]  # checked by configured()
            content=body,
            headers=headers,
            timeout=settings.retrain_webhook_timeout,
            follow_redirects=False,  # a redirect could bounce the signed body to another host
        )
        job.http_status = resp.status_code
        if resp.is_success:
            job.status = "sent"
        else:
            job.error = f"Webhook answered HTTP {resp.status_code}."
    except httpx.HTTPError as exc:
        job.error = f"Webhook unreachable ({type(exc).__name__})."  # no URL: it may hold a token
        logger.warning("Retrain webhook failed for model %s: %s", model.id, type(exc).__name__)
    db.commit()
    return job


def maybe_auto_trigger(db: Session, batch: MonitoringBatch) -> None:
    """Called after a batch completes. Never raises; failures only reach the log."""
    if not (settings.retrain_auto and configured()):
        return
    try:
        model = db.get(MLModel, batch.model_id)
        if model is None:
            return
        plan = mitigation.build_plan(db, model, batch.id)
        if plan.urgency == "now" and plan.retrain_recommended:
            job = trigger(db, model, trigger_kind="auto", requested_by="auto")
            logger.info("Auto retrain for %s: %s", model.name, job.status)
    except ConflictError:
        pass  # inside the cooldown, or nothing to train on
    except Exception:  # noqa: BLE001
        db.rollback()
        logger.exception("Auto retrain failed for batch %s", batch.id)


def redeem_download(db: Session, token: str) -> tuple[RetrainJob, bytes, RetrainPreview]:
    """Single-use. The signature and expiry are checked, then the job is claimed atomically."""
    payload = security.verify(token)
    if not payload or "job" not in payload:
        raise NotFoundError("This link is invalid or has expired.")
    try:
        job_id = uuid.UUID(payload["job"])
    except ValueError:
        raise NotFoundError("This link is invalid or has expired.") from None
    job = db.scalar(select(RetrainJob).where(RetrainJob.id == job_id).with_for_update())
    if job is None or job.downloaded_at is not None:
        raise NotFoundError("This link is invalid or has expired.")
    model = db.get(MLModel, job.model_id)
    if model is None:
        raise NotFoundError("This link is invalid or has expired.")
    opts = job.options
    frame, preview = mitigation.build_retrain_frame(
        db, model, opts["batches"], opts["recent_weight"], opts["importance"]
    )
    job.downloaded_at = datetime.now(UTC)
    db.commit()
    return job, mitigation.to_csv(frame), preview
