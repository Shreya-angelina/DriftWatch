from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.batch import MonitoringBatch
    from app.models.dataset import ReferenceDataset
    from app.models.ml_model import MLModel


class Baseline(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Frozen statistical profile of a reference dataset; batches are compared against it.

    Only one baseline per model may be active (enforced by a partial unique index).
    """

    __tablename__ = "baselines"
    __table_args__ = (
        UniqueConstraint("model_id", "version", name="uq_baselines_model_version"),
        Index(
            "uq_baselines_one_active_per_model",
            "model_id",
            unique=True,
            postgresql_where=text("is_active IS TRUE"),
        ),
    )

    model_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ml_models.id", ondelete="CASCADE"), index=True
    )
    dataset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("reference_datasets.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(String(120))
    version: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    row_count: Mapped[int] = mapped_column(Integer)

    # Per-feature profile: bin edges + reference proportions (numeric), category frequencies
    # (categorical), quantiles, mean/std, null fraction, and the raw reference sample used by KS.
    feature_profiles: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    prediction_profile: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    # Reference performance (when the reference dataset carries ground-truth labels).
    performance_profile: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # Thresholds and binning settings frozen at creation time.
    config: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )

    model: Mapped[MLModel] = relationship(back_populates="baselines")
    dataset: Mapped[ReferenceDataset] = relationship(back_populates="baselines")
    batches: Mapped[list[MonitoringBatch]] = relationship(back_populates="baseline")
