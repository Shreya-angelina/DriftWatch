from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class DatabaseHealth(BaseModel):
    status: Literal["up", "down"]
    latency_ms: float | None = None
    server_version: str | None = None
    schema_ready: bool = False
    error: str | None = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    app: str
    version: str
    environment: str
    time: datetime
    database: DatabaseHealth


class OverviewSummary(BaseModel):
    models: int
    reference_datasets: int
    baselines: int
    batches: int
    open_alerts: int
    critical_alerts: int
    last_batch_at: datetime | None
