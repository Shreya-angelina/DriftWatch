from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import BatchStatus, DriftScope, FeatureKind, HealthState, enum_type

if TYPE_CHECKING:
    from app.models.alert import Alert
    from app.models.baseline import Baseline
    from app.models.ml_model import MLModel


class MonitoringBatch(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One uploaded batch of production data, analysed against a baseline."""

    __tablename__ = "monitoring_batches"
    __table_args__ = (Index("ix_monitoring_batches_model_created", "model_id", "created_at"),)

    model_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ml_models.id", ondelete="CASCADE")
    )
    baseline_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("baselines.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(String(160))
    filename: Mapped[str] = mapped_column(String(255))
    storage_path: Mapped[str] = mapped_column(String(512))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    labeled_row_count: Mapped[int] = mapped_column(Integer, default=0)

    status: Mapped[BatchStatus] = mapped_column(
        enum_type(BatchStatus), default=BatchStatus.PENDING, index=True
    )
    error_message: Mapped[str | None] = mapped_column(Text)
    window_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    window_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Rolled-up verdict, denormalised for fast dashboards and historical comparison.
    health: Mapped[HealthState | None] = mapped_column(enum_type(HealthState))
    drift_score: Mapped[float | None] = mapped_column(Float)  # mean PSI across features
    max_psi: Mapped[float | None] = mapped_column(Float)
    prediction_psi: Mapped[float | None] = mapped_column(Float)
    drifted_feature_count: Mapped[int | None] = mapped_column(Integer)
    total_feature_count: Mapped[int | None] = mapped_column(Integer)
    # Optional Evidently report artefact (relative path under STORAGE_DIR).
    evidently_report_path: Mapped[str | None] = mapped_column(String(512))

    @property
    def has_report(self) -> bool:
        return bool(self.evidently_report_path)

    model: Mapped[MLModel] = relationship(back_populates="batches")
    baseline: Mapped[Baseline] = relationship(back_populates="batches")
    drift_results: Mapped[list[DriftResult]] = relationship(
        back_populates="batch", cascade="all, delete-orphan", passive_deletes=True
    )
    performance: Mapped[PerformanceMetric | None] = relationship(
        back_populates="batch", cascade="all, delete-orphan", passive_deletes=True, uselist=False
    )
    alerts: Mapped[list[Alert]] = relationship(back_populates="batch")


class DriftResult(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Drift statistics for one feature (or the prediction column) within one batch."""

    __tablename__ = "drift_results"
    __table_args__ = (
        UniqueConstraint("batch_id", "scope", "column_name", name="uq_drift_results_batch_column"),
        Index("ix_drift_results_column_created", "column_name", "created_at"),
    )

    batch_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("monitoring_batches.id", ondelete="CASCADE"), index=True
    )
    scope: Mapped[DriftScope] = mapped_column(enum_type(DriftScope), default=DriftScope.FEATURE)
    column_name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[FeatureKind] = mapped_column(enum_type(FeatureKind))

    psi: Mapped[float | None] = mapped_column(Float)
    ks_statistic: Mapped[float | None] = mapped_column(Float)  # numeric only
    ks_p_value: Mapped[float | None] = mapped_column(Float)  # numeric only
    chi2_p_value: Mapped[float | None] = mapped_column(Float)  # categorical only
    drift_detected: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )
    health: Mapped[HealthState] = mapped_column(enum_type(HealthState), default=HealthState.HEALTHY)

    # Summary stats (mean/std/quantiles or top categories) for reference vs current.
    reference_summary: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    current_summary: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    # Chart-ready distribution comparison: [{"label": str, "reference": float, "current": float}]
    distribution: Mapped[list[Any]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )

    batch: Mapped[MonitoringBatch] = relationship(back_populates="drift_results")


class PerformanceMetric(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Performance of the model on a batch, computed from ground-truth labels."""

    __tablename__ = "performance_metrics"

    batch_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("monitoring_batches.id", ondelete="CASCADE"),
        unique=True,
    )
    labeled_rows: Mapped[int] = mapped_column(Integer)

    # Classification
    accuracy: Mapped[float | None] = mapped_column(Float)
    precision: Mapped[float | None] = mapped_column(Float)
    recall: Mapped[float | None] = mapped_column(Float)
    f1: Mapped[float | None] = mapped_column(Float)
    roc_auc: Mapped[float | None] = mapped_column(Float)
    # Regression
    rmse: Mapped[float | None] = mapped_column(Float)
    mae: Mapped[float | None] = mapped_column(Float)
    r2: Mapped[float | None] = mapped_column(Float)

    # Confusion matrix, per-class metrics, residual summary, delta-vs-baseline, etc.
    details: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )

    batch: Mapped[MonitoringBatch] = relationship(back_populates="performance")
