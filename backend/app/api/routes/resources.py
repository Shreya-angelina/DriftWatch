"""Endpoints addressed by the id of a dataset, baseline, alert rule or alert."""

import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.enums import AlertSeverity, AlertStatus
from app.schemas.alerts import (
    AlertRead,
    AlertRuleRead,
    AlertRuleUpdate,
    AlertStatusUpdate,
)
from app.schemas.baselines import BaselineRead
from app.schemas.datasets import DatasetRead
from app.services import alerts as alert_service
from app.services import baselines as baseline_service
from app.services import datasets as dataset_service

router = APIRouter(tags=["resources"])


@router.get("/datasets/{dataset_id}", response_model=DatasetRead)
def get_dataset(dataset_id: uuid.UUID, db: Session = Depends(get_db)):
    return dataset_service.get_dataset(db, dataset_id)


@router.delete("/datasets/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dataset(dataset_id: uuid.UUID, db: Session = Depends(get_db)):
    dataset_service.delete_dataset(db, dataset_service.get_dataset(db, dataset_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/baselines/{baseline_id}", response_model=BaselineRead)
def get_baseline(baseline_id: uuid.UUID, db: Session = Depends(get_db)):
    return baseline_service.to_read(baseline_service.get_baseline(db, baseline_id))


@router.post("/baselines/{baseline_id}/activate", response_model=BaselineRead)
def activate_baseline(baseline_id: uuid.UUID, db: Session = Depends(get_db)):
    baseline = baseline_service.get_baseline(db, baseline_id)
    return baseline_service.to_read(baseline_service.activate_baseline(db, baseline))


@router.delete("/baselines/{baseline_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_baseline(baseline_id: uuid.UUID, db: Session = Depends(get_db)):
    baseline_service.delete_baseline(db, baseline_service.get_baseline(db, baseline_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/alert-rules/{rule_id}", response_model=AlertRuleRead)
def update_alert_rule(rule_id: uuid.UUID, payload: AlertRuleUpdate, db: Session = Depends(get_db)):
    return alert_service.update_rule(db, alert_service.get_rule(db, rule_id), payload)


@router.delete("/alert-rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_alert_rule(rule_id: uuid.UUID, db: Session = Depends(get_db)):
    alert_service.delete_rule(db, alert_service.get_rule(db, rule_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/alerts", response_model=list[AlertRead])
def list_alerts(
    model_id: uuid.UUID | None = None,
    status_filter: AlertStatus | None = Query(None, alias="status"),
    severity: AlertSeverity | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    return alert_service.list_alerts(
        db, model_id=model_id, status=status_filter, severity=severity, limit=limit, offset=offset
    )


@router.patch("/alerts/{alert_id}", response_model=AlertRead)
def update_alert(alert_id: uuid.UUID, payload: AlertStatusUpdate, db: Session = Depends(get_db)):
    return alert_service.set_alert_status(db, alert_service.get_alert(db, alert_id), payload.status)
