import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.enums import BatchStatus, HealthState, ModelVisibility, TaskType
from app.schemas.common import ORMModel


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


class ModelCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    model_version: str | None = Field(default=None, max_length=64)
    task_type: TaskType
    prediction_column: str = Field(min_length=1, max_length=120)
    probability_column: str | None = Field(default=None, max_length=120)
    target_column: str | None = Field(default=None, max_length=120)
    timestamp_column: str | None = Field(default=None, max_length=120)
    tags: list[str] = Field(default_factory=list, max_length=20)
    visibility: ModelVisibility = ModelVisibility.PRIVATE
    create_default_alert_rules: bool = True

    @field_validator(
        "name",
        "description",
        "model_version",
        "prediction_column",
        "probability_column",
        "target_column",
        "timestamp_column",
    )
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        return _clean(value)

    @model_validator(mode="after")
    def _contract(self) -> "ModelCreate":
        if not self.name or not self.prediction_column:
            raise ValueError("name and prediction_column must not be blank")
        columns = [
            c
            for c in (
                self.prediction_column,
                self.probability_column,
                self.target_column,
                self.timestamp_column,
            )
            if c
        ]
        if len(columns) != len(set(columns)):
            raise ValueError("prediction, probability, target and timestamp columns must differ")
        if self.probability_column and self.task_type != TaskType.CLASSIFICATION:
            raise ValueError("probability_column only applies to classification models")
        self.tags = sorted({t.strip() for t in self.tags if t.strip()})
        return self


class ModelUpdate(BaseModel):
    """The column contract is immutable: datasets and baselines are profiled against it."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    model_version: str | None = Field(default=None, max_length=64)
    is_active: bool | None = None
    visibility: ModelVisibility | None = None
    tags: list[str] | None = Field(default=None, max_length=20)


class ModelRead(ORMModel):
    id: uuid.UUID
    name: str
    description: str | None
    model_version: str | None
    task_type: TaskType
    prediction_column: str
    probability_column: str | None
    target_column: str | None
    timestamp_column: str | None
    is_active: bool
    visibility: ModelVisibility
    owner_id: uuid.UUID | None = None
    tags: list[str]
    created_at: datetime
    updated_at: datetime


class BaselineRef(BaseModel):
    id: uuid.UUID
    name: str
    version: int


class LatestBatchRef(BaseModel):
    id: uuid.UUID
    name: str
    status: BatchStatus
    health: HealthState | None
    drift_score: float | None
    max_psi: float | None
    created_at: datetime


class ModelSummary(ModelRead):
    dataset_count: int
    baseline_count: int
    batch_count: int
    open_alerts: int
    active_baseline: BaselineRef | None
    latest_batch: LatestBatchRef | None
