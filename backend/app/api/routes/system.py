from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models import MLModel
from app.schemas.mitigation import AttentionItem
from app.schemas.system import HealthResponse, OverviewSummary
from app.services import mitigation
from app.services.system import build_overview, check_database

router = APIRouter(tags=["system"])  # open: probes only
summary_router = APIRouter(tags=["system"])  # protected: registry-wide data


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


@summary_router.get(
    "/overview/summary", response_model=OverviewSummary, summary="Registry-wide counts"
)
def overview_summary(db: Session = Depends(get_db)) -> OverviewSummary:
    return build_overview(db)


_URGENCY_RANK = {"now": 0, "schedule": 1, "monitor": 2, "none": 3}


@summary_router.get(
    "/overview/attention",
    response_model=list[AttentionItem],
    summary="Every model with its recommended urgency, most urgent first",
)
def attention(db: Session = Depends(get_db)):
    items = []
    for model in db.scalars(select(MLModel)):
        plan = mitigation.build_plan(db, model)
        items.append(
            AttentionItem(
                model_id=model.id,
                name=model.name,
                urgency=plan.urgency,
                health=plan.health,
                batch_name=plan.batch_name,
                headline=plan.headline,
                top_action=plan.actions[0].title if plan.actions else None,
                retrain_recommended=plan.retrain_recommended,
            )
        )
    items.sort(key=lambda i: (_URGENCY_RANK[i.urgency], i.name.lower()))
    return items
