from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import (
    AlertMetric,
    AlertOperator,
    AlertSeverity,
    AlertStatus,
    enum_type,
)

if TYPE_CHECKING:
    from app.models.batch import MonitoringBatch
    from app.models.ml_model import MLModel


class AlertRule(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Threshold rule evaluated after every completed batch."""

    __tablename__ = "alert_rules"

    model_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ml_models.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(160))
    metric: Mapped[AlertMetric] = mapped_column(enum_type(AlertMetric))
    operator: Mapped[AlertOperator] = mapped_column(enum_type(AlertOperator))
    threshold: Mapped[float] = mapped_column(Float)
    severity: Mapped[AlertSeverity] = mapped_column(
        enum_type(AlertSeverity), default=AlertSeverity.WARNING
    )
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))

    model: Mapped[MLModel] = relationship(back_populates="alert_rules")
    alerts: Mapped[list[Alert]] = relationship(back_populates="rule")


class Alert(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A fired alert. Rows are kept after their rule is deleted (rule_id becomes NULL)."""

    __tablename__ = "alerts"
    __table_args__ = (Index("ix_alerts_model_status_created", "model_id", "status", "created_at"),)

    model_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ml_models.id", ondelete="CASCADE")
    )
    batch_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("monitoring_batches.id", ondelete="SET NULL"), index=True
    )
    rule_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("alert_rules.id", ondelete="SET NULL"), index=True
    )

    severity: Mapped[AlertSeverity] = mapped_column(enum_type(AlertSeverity))
    status: Mapped[AlertStatus] = mapped_column(
        enum_type(AlertStatus), default=AlertStatus.OPEN, index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    metric: Mapped[AlertMetric | None] = mapped_column(enum_type(AlertMetric))
    observed_value: Mapped[float | None] = mapped_column(Float)
    threshold: Mapped[float | None] = mapped_column(Float)
    context: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    model: Mapped[MLModel] = relationship(back_populates="alerts")
    batch: Mapped[MonitoringBatch | None] = relationship(back_populates="alerts")
    rule: Mapped[AlertRule | None] = relationship(back_populates="alerts")
