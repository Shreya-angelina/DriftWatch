"""Batch monitoring: validate + store an upload synchronously, analyse it in the background."""

import logging
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
from fastapi import UploadFile
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import ConflictError, NotFoundError, ValidationFailed
from app.db import session as db_session
from app.models import (
    Baseline,
    DriftResult,
    MLModel,
    MonitoringBatch,
    PerformanceMetric,
)
from app.models.enums import BatchStatus, DriftScope, FeatureKind
from app.services import alerts as alert_service
from app.services import notifications, storage
from app.services import retrain as retrain_service
from app.services.baselines import get_active_baseline, get_baseline
from app.services.drift.config import DriftConfig
from app.services.drift.metrics import worst
from app.services.drift.profiles import ColumnDrift, compare_profile
from app.services.performance import (
    compute_performance,
    delta_against_baseline,
    metric_values,
)
from app.services.reports import generate_drift_report
from app.services.tables import read_table

logger = logging.getLogger(__name__)


def get_batch(db: Session, batch_id: uuid.UUID) -> MonitoringBatch:
    batch = db.get(MonitoringBatch, batch_id)
    if batch is None:
        raise NotFoundError(f"Batch {batch_id} not found.")
    return batch


def list_batches(
    db: Session, model_id: uuid.UUID, limit: int = 50, offset: int = 0
) -> list[MonitoringBatch]:
    return list(
        db.scalars(
            select(MonitoringBatch)
            .where(MonitoringBatch.model_id == model_id)
            .order_by(MonitoringBatch.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    )


# --------------------------------------------------------------- intake


def _required_columns(baseline: Baseline) -> list[str]:
    return [*baseline.feature_profiles, *(baseline.prediction_profile or {}).get("columns", {})]


def _window(frame: pd.DataFrame, model: MLModel) -> tuple[datetime | None, datetime | None]:
    if not model.timestamp_column or model.timestamp_column not in frame:
        return None, None
    stamps = pd.to_datetime(frame[model.timestamp_column], errors="coerce", utc=True).dropna()
    if stamps.empty:
        return None, None
    return stamps.min().to_pydatetime(), stamps.max().to_pydatetime()


def create_batch(
    db: Session,
    model: MLModel,
    upload: UploadFile,
    name: str | None,
    baseline_id: uuid.UUID | None,
) -> MonitoringBatch:
    if baseline_id:
        baseline = get_baseline(db, baseline_id)
        if baseline.model_id != model.id:
            raise NotFoundError(f"Baseline {baseline_id} does not belong to this model.")
    else:
        baseline = get_active_baseline(db, model.id)
        if baseline is None:
            raise ConflictError(
                "This model has no active baseline. Create one before uploading batches."
            )

    stored = storage.save_upload(upload, f"batches/{model.id}")
    try:
        frame = read_table(stored.absolute_path)
        missing = [c for c in _required_columns(baseline) if c not in frame.columns]
        if missing:
            raise ValidationFailed(
                f"Batch is missing {len(missing)} column(s) required by baseline "
                f"'{baseline.name}'.",
                details={"missing_columns": missing},
            )
        start, end = _window(frame, model)
        labeled = (
            int(frame[model.target_column].notna().sum())
            if model.target_column and model.target_column in frame
            else 0
        )
        batch = MonitoringBatch(
            model_id=model.id,
            baseline_id=baseline.id,
            name=(name or Path(stored.filename).stem).strip()[:160],
            filename=stored.filename,
            storage_path=stored.relative_path,
            size_bytes=stored.size_bytes,
            row_count=len(frame),
            labeled_row_count=labeled,
            status=BatchStatus.PENDING,
            window_start=start,
            window_end=end,
        )
        db.add(batch)
        db.commit()
    except Exception:
        db.rollback()
        storage.delete_file(stored.relative_path)
        raise
    return batch


def prepare_reprocess(db: Session, batch: MonitoringBatch) -> MonitoringBatch:
    if batch.status in {BatchStatus.PENDING, BatchStatus.PROCESSING}:
        raise ConflictError("This batch is already queued or processing.")
    batch.status = BatchStatus.PENDING
    batch.error_message = None
    db.commit()
    return batch


def delete_batch(db: Session, batch: MonitoringBatch) -> None:
    paths = [batch.storage_path, batch.evidently_report_path]
    db.delete(batch)
    db.commit()
    for path in paths:
        storage.delete_file(path)


# ----------------------------------------------------------- processing


def process_batch(batch_id: uuid.UUID) -> None:
    """Background entry point. Owns its session; any failure is recorded on the batch."""
    db = db_session.SessionLocal()
    try:
        batch = db.get(MonitoringBatch, batch_id)
        if batch is None:
            return
        batch.status = BatchStatus.PROCESSING
        batch.started_at = datetime.now(UTC)
        batch.error_message = None
        db.commit()
        try:
            _analyse(db, batch)
        except Exception as exc:
            logger.exception("Batch %s failed", batch_id)
            db.rollback()
            failed = db.get(MonitoringBatch, batch_id)
            if failed is not None:
                failed.status = BatchStatus.FAILED
                failed.error_message = f"{type(exc).__name__}: {exc}"[:1000]
                failed.completed_at = datetime.now(UTC)
                db.commit()
    finally:
        db.close()


def _drift_row(
    batch_id: uuid.UUID, scope: DriftScope, name: str, drift: ColumnDrift
) -> DriftResult:
    return DriftResult(
        batch_id=batch_id,
        scope=scope,
        column_name=name,
        kind=drift.kind,
        psi=drift.psi,
        ks_statistic=drift.ks_statistic,
        ks_p_value=drift.ks_p_value,
        chi2_p_value=drift.chi2_p_value,
        drift_detected=drift.drift_detected,
        health=drift.health,
        reference_summary=drift.reference_summary,
        current_summary=drift.current_summary,
        distribution=drift.distribution,
    )


def _performance_row(
    batch: MonitoringBatch, model: MLModel, baseline: Baseline, frame: pd.DataFrame
) -> PerformanceMetric | None:
    if not (model.target_column and model.target_column in frame):
        return None
    if model.prediction_column not in frame:
        return None
    proba = frame[model.probability_column] if model.probability_column in frame else None
    result = compute_performance(
        model.task_type, frame[model.target_column], frame[model.prediction_column], proba
    )
    if result is None:
        return None
    current = metric_values(result, model.task_type)
    reference = (baseline.performance_profile or {}).get("metrics")
    details = {
        **result.get("details", {}),
        "baseline": reference,
        "delta": delta_against_baseline(current, reference),
    }
    return PerformanceMetric(
        batch_id=batch.id,
        labeled_rows=result["labeled_rows"],
        details=details,
        **current,
    )


def _analyse(db: Session, batch: MonitoringBatch) -> None:
    baseline, model = batch.baseline, batch.model
    cfg = DriftConfig(**baseline.config)
    frame = read_table(storage.resolve(batch.storage_path))

    # Re-processing starts from a clean slate.
    db.execute(delete(DriftResult).where(DriftResult.batch_id == batch.id))
    db.execute(delete(PerformanceMetric).where(PerformanceMetric.batch_id == batch.id))

    rows: list[DriftResult] = []
    for name, profile in baseline.feature_profiles.items():
        rows.append(
            _drift_row(
                batch.id, DriftScope.FEATURE, name, compare_profile(profile, frame[name], cfg)
            )
        )
    for name, entry in (baseline.prediction_profile or {}).get("columns", {}).items():
        rows.append(
            _drift_row(
                batch.id,
                DriftScope.PREDICTION,
                name,
                compare_profile(entry["profile"], frame[name], cfg),
            )
        )
    db.add_all(rows)

    features = [r for r in rows if r.scope == DriftScope.FEATURE]
    predictions = [r for r in rows if r.scope == DriftScope.PREDICTION]
    psis = [r.psi for r in features if r.psi is not None]
    prediction_psis = [r.psi for r in predictions if r.psi is not None]

    batch.row_count = len(frame)
    batch.total_feature_count = len(features)
    batch.drifted_feature_count = sum(r.drift_detected for r in features)
    batch.drift_score = sum(psis) / len(psis) if psis else None
    batch.max_psi = max(psis, default=None)
    batch.prediction_psi = max(prediction_psis, default=None)
    batch.health = worst([r.health for r in rows])

    performance = _performance_row(batch, model, baseline, frame)
    if performance is not None:
        db.add(performance)
        batch.labeled_row_count = performance.labeled_rows

    fired = alert_service.evaluate_batch(db, batch, rows, performance)
    batch.status = BatchStatus.COMPLETED
    batch.completed_at = datetime.now(UTC)
    db.commit()
    notifications.notify_alerts(batch, fired)
    retrain_service.maybe_auto_trigger(db, batch)

    if settings.evidently_reports:
        _attach_report(db, batch, frame, rows)


def _attach_report(
    db: Session, batch: MonitoringBatch, frame: pd.DataFrame, rows: list[DriftResult]
) -> None:
    """Optional Evidently HTML report; a failure here never affects the completed batch."""
    dataset = batch.baseline.dataset
    try:
        reference = read_table(storage.resolve(dataset.storage_path))
    except Exception:
        logger.warning("Reference file unavailable; skipping Evidently report for %s", batch.id)
        return
    numerical = [r.column_name for r in rows if r.kind == FeatureKind.NUMERIC]
    categorical = [r.column_name for r in rows if r.kind != FeatureKind.NUMERIC]
    relative = f"reports/{batch.model_id}/{batch.id}.html"
    if generate_drift_report(
        reference,
        frame,
        numerical,
        categorical,
        storage.resolve(relative),
        settings.evidently_max_rows,
    ):
        batch.evidently_report_path = relative
        db.commit()
