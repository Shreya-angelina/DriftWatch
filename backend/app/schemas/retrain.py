import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class RetrainRequest(BaseModel):
    batches: int = Field(3, ge=1, le=12)
    recent_weight: float = Field(2.0, gt=0, le=20)
    importance: bool = True


class RetrainJobRead(ORMModel):
    id: uuid.UUID
    batch_id: uuid.UUID | None
    trigger: str
    status: str
    http_status: int | None
    error: str | None
    requested_by: str | None
    options: dict[str, Any]
    downloaded_at: datetime | None
    created_at: datetime


class RetrainOverview(BaseModel):
    configured: bool
    mode: str = "builtin"
    auto: bool
    cooldown_hours: float
    jobs: list[RetrainJobRead]
