import time

from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models import Alert, Baseline, MLModel, MonitoringBatch, ReferenceDataset
from app.models.enums import AlertSeverity, AlertStatus
from app.schemas.system import DatabaseHealth, OverviewSummary


def check_database(db: Session) -> DatabaseHealth:
    """Round-trip to PostgreSQL and verify every expected table exists."""
    started = time.perf_counter()
    try:
        version = db.execute(text("SHOW server_version")).scalar_one()
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
        existing = set(inspect(db.get_bind()).get_table_names())
        schema_ready = set(Base.metadata.tables) <= existing
    except SQLAlchemyError as exc:
        return DatabaseHealth(status="down", error=exc.__class__.__name__)
    return DatabaseHealth(
        status="up", latency_ms=latency_ms, server_version=str(version), schema_ready=schema_ready
    )


def _count(db: Session, entity: type, *where) -> int:
    return db.execute(select(func.count()).select_from(entity).where(*where)).scalar_one()


def build_overview(db: Session) -> OverviewSummary:
    open_alert = Alert.status == AlertStatus.OPEN
    return OverviewSummary(
        models=_count(db, MLModel),
        reference_datasets=_count(db, ReferenceDataset),
        baselines=_count(db, Baseline),
        batches=_count(db, MonitoringBatch),
        open_alerts=_count(db, Alert, open_alert),
        critical_alerts=_count(db, Alert, open_alert, Alert.severity == AlertSeverity.CRITICAL),
        last_batch_at=db.execute(select(func.max(MonitoringBatch.created_at))).scalar_one(),
    )
