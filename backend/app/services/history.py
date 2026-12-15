"""Historical views: per-model timeline, per-column trend, and batch-vs-batch comparison."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import DriftResult, MLModel, MonitoringBatch, PerformanceMetric
from app.models.enums import BatchStatus, DriftScope
from app.schemas.batches import (
    BatchComparison,
    BatchRead,
    ColumnChange,
    ColumnHistoryPoint,
    HistoryPoint,
)
from app.services.performance import METRICS, delta_against_baseline

_AT = func.coalesce(MonitoringBatch.window_end, MonitoringBatch.created_at)


def model_history(db: Session, model: MLModel, limit: int = 30) -> list[HistoryPoint]:
    """Completed batches, oldest first, ready to plot."""
    rows = db.execute(
        select(MonitoringBatch, PerformanceMetric)
        .outerjoin(PerformanceMetric, PerformanceMetric.batch_id == MonitoringBatch.id)
        .where(
            MonitoringBatch.model_id == model.id, MonitoringBatch.status == BatchStatus.COMPLETED
        )
        .order_by(_AT.desc())
        .limit(limit)
    ).all()
    names = METRICS[model.task_type]
    points = [
        HistoryPoint(
            batch_id=batch.id,
            name=batch.name,
            at=batch.window_end or batch.created_at,
            health=batch.health,
            drift_score=batch.drift_score,
            max_psi=batch.max_psi,
            prediction_psi=batch.prediction_psi,
            drifted_feature_count=batch.drifted_feature_count,
            total_feature_count=batch.total_feature_count,
            metrics={n: getattr(perf, n) if perf else None for n in names},
        )
        for batch, perf in rows
    ]
    return list(reversed(points))


def column_history(
    db: Session, model_id: uuid.UUID, column: str, scope: DriftScope, limit: int = 30
) -> list[ColumnHistoryPoint]:
    rows = db.execute(
        select(MonitoringBatch, DriftResult)
        .join(DriftResult, DriftResult.batch_id == MonitoringBatch.id)
        .where(
            MonitoringBatch.model_id == model_id,
            MonitoringBatch.status == BatchStatus.COMPLETED,
            DriftResult.column_name == column,
            DriftResult.scope == scope,
        )
        .order_by(_AT.desc())
        .limit(limit)
    ).all()
    return [
        ColumnHistoryPoint(
            batch_id=batch.id,
            name=batch.name,
            at=batch.window_end or batch.created_at,
            psi=result.psi,
            ks_statistic=result.ks_statistic,
            health=result.health,
        )
        for batch, result in reversed(rows)
    ]


def compare_batches(
    db: Session, model: MLModel, batch_a: MonitoringBatch, batch_b: MonitoringBatch
) -> BatchComparison:
    for batch in (batch_a, batch_b):
        if batch.model_id != model.id:
            raise NotFoundError(f"Batch {batch.id} does not belong to this model.")

    def by_column(batch: MonitoringBatch) -> dict[tuple[DriftScope, str], DriftResult]:
        found = db.scalars(select(DriftResult).where(DriftResult.batch_id == batch.id))
        return {(r.scope, r.column_name): r for r in found}

    a, b = by_column(batch_a), by_column(batch_b)
    changes = []
    for key in sorted(set(a) | set(b), key=lambda k: (k[0].value, k[1])):
        ra, rb = a.get(key), b.get(key)
        psi_a, psi_b = (ra.psi if ra else None), (rb.psi if rb else None)
        changes.append(
            ColumnChange(
                column_name=key[1],
                scope=key[0],
                psi_a=psi_a,
                psi_b=psi_b,
                delta=round(psi_b - psi_a, 6) if psi_a is not None and psi_b is not None else None,
                health_a=ra.health if ra else None,
                health_b=rb.health if rb else None,
            )
        )
    changes.sort(key=lambda c: abs(c.delta) if c.delta is not None else -1, reverse=True)

    perf = {
        row.batch_id: row
        for row in db.scalars(
            select(PerformanceMetric).where(
                PerformanceMetric.batch_id.in_([batch_a.id, batch_b.id])
            )
        )
    }
    names = METRICS[model.task_type]

    def values(batch: MonitoringBatch) -> dict[str, float | None]:
        if batch.id not in perf:
            return {}
        return {n: getattr(perf[batch.id], n) for n in names}

    return BatchComparison(
        a=BatchRead.model_validate(batch_a),
        b=BatchRead.model_validate(batch_b),
        columns=changes,
        metric_deltas=delta_against_baseline(values(batch_b), values(batch_a)),
    )
