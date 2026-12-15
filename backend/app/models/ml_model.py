from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import TaskType, enum_type

if TYPE_CHECKING:
    from app.models.alert import Alert, AlertRule
    from app.models.baseline import Baseline
    from app.models.batch import MonitoringBatch
    from app.models.dataset import ReferenceDataset


class MLModel(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A registered production model whose reliability is being monitored."""

    __tablename__ = "ml_models"

    name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(Text)
    model_version: Mapped[str | None] = mapped_column(String(64))
    task_type: Mapped[TaskType] = mapped_column(enum_type(TaskType))

    # Column contract: how this model's datasets/batches are laid out.
    prediction_column: Mapped[str] = mapped_column(String(120))
    probability_column: Mapped[str | None] = mapped_column(String(120))
    target_column: Mapped[str | None] = mapped_column(String(120))  # ground-truth labels
    timestamp_column: Mapped[str | None] = mapped_column(String(120))

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    tags: Mapped[list[Any]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))

    datasets: Mapped[list[ReferenceDataset]] = relationship(
        back_populates="model", cascade="all, delete-orphan", passive_deletes=True
    )
    baselines: Mapped[list[Baseline]] = relationship(
        back_populates="model", cascade="all, delete-orphan", passive_deletes=True
    )
    batches: Mapped[list[MonitoringBatch]] = relationship(
        back_populates="model", cascade="all, delete-orphan", passive_deletes=True
    )
    alert_rules: Mapped[list[AlertRule]] = relationship(
        back_populates="model", cascade="all, delete-orphan", passive_deletes=True
    )
    alerts: Mapped[list[Alert]] = relationship(
        back_populates="model", cascade="all, delete-orphan", passive_deletes=True
    )
