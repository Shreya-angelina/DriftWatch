import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.models.enums import BatchStatus, DriftScope, FeatureKind, HealthState
from app.schemas.common import ORMModel


class BatchRead(ORMModel):
    id: uuid.UUID
    model_id: uuid.UUID
    baseline_id: uuid.UUID
    name: str
    filename: str
    size_bytes: int
    row_count: int
    labeled_row_count: int
    status: BatchStatus
    error_message: str | None
    window_start: datetime | None
    window_end: datetime | None
    started_at: datetime | None
    completed_at: datetime | None
    health: HealthState | None
    drift_score: float | None
    max_psi: float | None
    prediction_psi: float | None
    drifted_feature_count: int | None
    total_feature_count: int | None
    has_report: bool = False
    created_at: datetime


class DriftResultRead(ORMModel):
    id: uuid.UUID
    scope: DriftScope
    column_name: str
    kind: FeatureKind
    psi: float | None
    ks_statistic: float | None
    ks_p_value: float | None
    chi2_p_value: float | None
    drift_detected: bool
    health: HealthState
    reference_summary: dict[str, Any]
    current_summary: dict[str, Any]
    distribution: list[dict[str, Any]]


class PerformanceRead(ORMModel):
    labeled_rows: int
    accuracy: float | None
    precision: float | None
    recall: float | None
    f1: float | None
    roc_auc: float | None
    rmse: float | None
    mae: float | None
    r2: float | None
    details: dict[str, Any]


class BatchDetail(BatchRead):
    baseline_name: str
    baseline_version: int
    drift_results: list[DriftResultRead]
    performance: PerformanceRead | None


class HistoryPoint(BaseModel):
    batch_id: uuid.UUID
    name: str
    at: datetime  # window_end when known, otherwise upload time
    health: HealthState | None
    drift_score: float | None
    max_psi: float | None
    prediction_psi: float | None
    drifted_feature_count: int | None
    total_feature_count: int | None
    metrics: dict[str, float | None]


class ColumnHistoryPoint(BaseModel):
    batch_id: uuid.UUID
    name: str
    at: datetime
    psi: float | None
    ks_statistic: float | None
    health: HealthState


class ColumnChange(BaseModel):
    column_name: str
    scope: DriftScope
    psi_a: float | None
    psi_b: float | None
    delta: float | None
    health_a: HealthState | None
    health_b: HealthState | None


class BatchComparison(BaseModel):
    a: BatchRead
    b: BatchRead
    columns: list[ColumnChange]
    metric_deltas: dict[str, float]
