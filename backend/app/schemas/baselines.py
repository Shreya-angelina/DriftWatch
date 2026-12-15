import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import FeatureKind
from app.services.drift.config import DriftConfig


class BaselineCreate(BaseModel):
    dataset_id: uuid.UUID
    name: str | None = Field(default=None, max_length=120)
    activate: bool = True
    config: DriftConfig | None = None  # defaults come from the server settings


class BaselineFeature(BaseModel):
    name: str
    kind: FeatureKind
    null_fraction: float | None
    summary: dict[str, Any]


class BaselineRead(BaseModel):
    id: uuid.UUID
    model_id: uuid.UUID
    dataset_id: uuid.UUID
    name: str
    version: int
    is_active: bool
    row_count: int
    config: DriftConfig
    feature_count: int
    prediction_columns: list[str]
    performance_profile: dict[str, Any] | None
    features: list[BaselineFeature]
    created_at: datetime
