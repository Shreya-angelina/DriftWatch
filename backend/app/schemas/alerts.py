import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import AlertMetric, AlertOperator, AlertSeverity, AlertStatus
from app.schemas.common import ORMModel


class AlertRuleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    metric: AlertMetric
    operator: AlertOperator
    threshold: float
    severity: AlertSeverity = AlertSeverity.WARNING
    enabled: bool = True


class AlertRuleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    operator: AlertOperator | None = None
    threshold: float | None = None
    severity: AlertSeverity | None = None
    enabled: bool | None = None


class AlertRuleRead(ORMModel):
    id: uuid.UUID
    model_id: uuid.UUID
    name: str
    metric: AlertMetric
    operator: AlertOperator
    threshold: float
    severity: AlertSeverity
    enabled: bool
    created_at: datetime


class AlertRead(ORMModel):
    id: uuid.UUID
    model_id: uuid.UUID
    batch_id: uuid.UUID | None
    rule_id: uuid.UUID | None
    severity: AlertSeverity
    status: AlertStatus
    title: str
    message: str
    metric: AlertMetric | None
    observed_value: float | None
    threshold: float | None
    context: dict[str, Any]
    created_at: datetime
    acknowledged_at: datetime | None
    resolved_at: datetime | None


class AlertStatusUpdate(BaseModel):
    status: AlertStatus
