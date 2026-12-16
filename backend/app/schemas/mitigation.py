import uuid
from typing import Literal

from pydantic import BaseModel

from app.models.enums import HealthState

Category = Literal["data_quality", "retrain", "recalibrate", "encoder", "labels", "investigate"]
Urgency = Literal["none", "monitor", "schedule", "now"]


class MitigationAction(BaseModel):
    id: str
    priority: int  # 1 = do first
    category: Category
    title: str
    detail: str
    columns: list[str] = []
    evidence: list[str] = []


class SustainedColumn(BaseModel):
    column: str
    consecutive_batches: int


class MitigationPlan(BaseModel):
    model_id: uuid.UUID
    batch_id: uuid.UUID | None
    batch_name: str | None
    health: HealthState | None
    urgency: Urgency
    headline: str
    retrain_recommended: bool
    actions: list[MitigationAction]
    sustained: list[SustainedColumn]


class WeightingInfo(BaseModel):
    method: Literal["none", "importance"]
    domain_auc: float | None  # how separable reference vs production is (0.5 = indistinguishable)
    effective_sample_size: float | None
    min_weight: float | None
    max_weight: float | None
    note: str | None = None


class RetrainPreview(BaseModel):
    model_id: uuid.UUID
    reference_rows: int
    recent_rows: int
    recent_unlabeled_dropped: int
    total_rows: int
    batches: list[str]
    feature_columns: list[str]
    target_column: str | None
    weighting: WeightingInfo


class AttentionItem(BaseModel):
    model_id: uuid.UUID
    name: str
    urgency: Urgency
    health: HealthState | None
    batch_name: str | None
    headline: str
    top_action: str | None
    retrain_recommended: bool
