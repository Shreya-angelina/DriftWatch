from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import Principal, get_current_principal
from app.core.config import settings
from app.db.session import get_db
from app.schemas.system import HealthResponse, OverviewSummary
from app.services.system import build_overview, check_database

router = APIRouter(tags=["system"])


@router.get("/health/live", summary="Liveness probe (no dependencies)")
def live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health", response_model=HealthResponse, summary="Readiness incl. PostgreSQL")
def health(db: Session = Depends(get_db)) -> HealthResponse:
    database = check_database(db)
    return HealthResponse(
        status="ok" if database.status == "up" and database.schema_ready else "degraded",
        app=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        time=datetime.now(UTC),
        database=database,
    )


@router.get("/overview/summary", response_model=OverviewSummary, summary="Registry-wide counts")
def overview_summary(
    _: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
) -> OverviewSummary:
    return build_overview(db)
