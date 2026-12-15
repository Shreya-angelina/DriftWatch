import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.models.enums import FeatureKind
from app.schemas.common import ORMModel


class ColumnInfo(BaseModel):
    name: str
    dtype: str
    kind: FeatureKind
    role: str  # feature | prediction | probability | target | timestamp | ignored
    null_fraction: float
    unique_count: int
    note: str | None = None


class DatasetRead(ORMModel):
    id: uuid.UUID
    model_id: uuid.UUID
    filename: str
    size_bytes: int
    sha256: str
    row_count: int
    column_count: int
    columns: list[ColumnInfo]
    created_at: datetime

    @property
    def feature_count(self) -> int:
        return sum(1 for c in self.columns if c.role == "feature")


class DatasetPreview(BaseModel):
    columns: list[str]
    rows: list[dict[str, Any]]
