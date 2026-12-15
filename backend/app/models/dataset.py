from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import BigInteger, ForeignKey, Index, Integer, String, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.baseline import Baseline
    from app.models.ml_model import MLModel


class ReferenceDataset(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """An uploaded reference (training / known-good) dataset for a model."""

    __tablename__ = "reference_datasets"
    __table_args__ = (Index("ix_reference_datasets_model_created", "model_id", "created_at"),)

    model_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ml_models.id", ondelete="CASCADE")
    )
    filename: Mapped[str] = mapped_column(String(255))
    storage_path: Mapped[str] = mapped_column(String(512))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    row_count: Mapped[int] = mapped_column(Integer)
    column_count: Mapped[int] = mapped_column(Integer)
    # [{"name": str, "dtype": str, "kind": FeatureKind, "role": "feature|prediction|target|ignored",
    #   "null_fraction": float, "unique_count": int}]
    columns: Mapped[list[Any]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )

    model: Mapped[MLModel] = relationship(back_populates="datasets")
    baselines: Mapped[list[Baseline]] = relationship(back_populates="dataset")
