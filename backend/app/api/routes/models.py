import uuid

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.alerts import AlertRuleCreate, AlertRuleRead
from app.schemas.baselines import BaselineCreate, BaselineRead
from app.schemas.datasets import DatasetRead
from app.schemas.ml_models import ModelCreate, ModelRead, ModelSummary, ModelUpdate
from app.services import alerts as alert_service
from app.services import baselines as baseline_service
from app.services import datasets as dataset_service
from app.services import ml_models as model_service

router = APIRouter(prefix="/models", tags=["models"])


@router.post("", response_model=ModelRead, status_code=status.HTTP_201_CREATED)
def register_model(payload: ModelCreate, db: Session = Depends(get_db)):
    return model_service.create_model(db, payload)


@router.get("", response_model=list[ModelSummary])
def list_models(db: Session = Depends(get_db)):
    return model_service.list_summaries(db)


@router.get("/{model_id}", response_model=ModelSummary)
def get_model(model_id: uuid.UUID, db: Session = Depends(get_db)):
    return model_service.summarise(db, [model_service.get_model(db, model_id)])[0]


@router.patch("/{model_id}", response_model=ModelRead)
def update_model(model_id: uuid.UUID, payload: ModelUpdate, db: Session = Depends(get_db)):
    return model_service.update_model(db, model_service.get_model(db, model_id), payload)


@router.delete("/{model_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_model(model_id: uuid.UUID, db: Session = Depends(get_db)):
    model_service.delete_model(db, model_service.get_model(db, model_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---- reference datasets


@router.get("/{model_id}/datasets", response_model=list[DatasetRead])
def list_datasets(model_id: uuid.UUID, db: Session = Depends(get_db)):
    model_service.get_model(db, model_id)
    return dataset_service.list_datasets(db, model_id)


@router.post(
    "/{model_id}/datasets", response_model=DatasetRead, status_code=status.HTTP_201_CREATED
)
def upload_dataset(
    model_id: uuid.UUID,
    file: UploadFile = File(..., description="CSV or Parquet reference dataset"),
    ignore_columns: str = Form("", description="Comma-separated columns to exclude from drift"),
    db: Session = Depends(get_db),
):
    model = model_service.get_model(db, model_id)
    ignored = {c.strip() for c in ignore_columns.split(",") if c.strip()}
    return dataset_service.create_dataset(db, model, file, ignored)


# ---- baselines


@router.get("/{model_id}/baselines", response_model=list[BaselineRead])
def list_baselines(model_id: uuid.UUID, db: Session = Depends(get_db)):
    model_service.get_model(db, model_id)
    return [baseline_service.to_read(b) for b in baseline_service.list_baselines(db, model_id)]


@router.post(
    "/{model_id}/baselines", response_model=BaselineRead, status_code=status.HTTP_201_CREATED
)
def create_baseline(model_id: uuid.UUID, payload: BaselineCreate, db: Session = Depends(get_db)):
    model = model_service.get_model(db, model_id)
    return baseline_service.to_read(baseline_service.create_baseline(db, model, payload))


# ---- alert rules


@router.get("/{model_id}/alert-rules", response_model=list[AlertRuleRead])
def list_alert_rules(model_id: uuid.UUID, db: Session = Depends(get_db)):
    model_service.get_model(db, model_id)
    return alert_service.list_rules(db, model_id)


@router.post(
    "/{model_id}/alert-rules", response_model=AlertRuleRead, status_code=status.HTTP_201_CREATED
)
def create_alert_rule(model_id: uuid.UUID, payload: AlertRuleCreate, db: Session = Depends(get_db)):
    model_service.get_model(db, model_id)
    return alert_service.create_rule(db, model_id, payload)
