"""Batch monitoring, drift results and historical comparison."""

import uuid

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from fastapi.responses import Response as RawResponse
from sqlalchemy.orm import Session

from app.api.deps import Principal, authorize_model, get_current_principal
from app.core.errors import NotFoundError
from app.db.session import get_db
from app.models import MonitoringBatch
from app.models.enums import DriftScope
from app.schemas.batches import (
    BatchComparison,
    BatchDetail,
    BatchRead,
    ColumnHistoryPoint,
    HistoryPoint,
)
from app.schemas.mitigation import MitigationPlan, RetrainPreview
from app.services import audit as audit_service
from app.services import batches as batch_service
from app.services import history as history_service
from app.services import mitigation as mitigation_service
from app.services import ml_models as model_service
from app.services import storage

router = APIRouter(tags=["monitoring"])


def _detail(batch: MonitoringBatch) -> BatchDetail:
    results = sorted(
        batch.drift_results,
        key=lambda r: (r.scope != DriftScope.PREDICTION, -(r.psi if r.psi is not None else -1)),
    )
    return BatchDetail.model_validate(
        {
            **BatchRead.model_validate(batch).model_dump(),
            "baseline_name": batch.baseline.name,
            "baseline_version": batch.baseline.version,
            "drift_results": results,
            "performance": batch.performance,
        }
    )


@router.get("/models/{model_id}/batches", response_model=list[BatchRead])
def list_batches(
    model_id: uuid.UUID,
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    authorize_model(
        db, model_service.get_model(db, model_id), principal, write=False, request=request
    )
    return batch_service.list_batches(db, model_id, limit, offset)


@router.post(
    "/models/{model_id}/batches",
    response_model=BatchRead,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload a production batch; analysis runs in the background",
)
def upload_batch(
    model_id: uuid.UUID,
    background: BackgroundTasks,
    request: Request,
    file: UploadFile = File(..., description="CSV or Parquet production batch"),
    name: str | None = Form(None),
    baseline_id: uuid.UUID | None = Form(None, description="Defaults to the active baseline"),
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    model = authorize_model(
        db, model_service.get_model(db, model_id), principal, write=True, request=request
    )
    batch = batch_service.create_batch(db, model, file, name, baseline_id)
    audit_service.log_event(
        db,
        action="batch.upload",
        user=principal.user,
        resource_type="batch",
        resource_id=batch.id,
        request=request,
        details={"model_id": str(model.id), "row_count": batch.row_count},
    )
    background.add_task(batch_service.process_batch, batch.id)
    return batch


@router.get("/batches/{batch_id}", response_model=BatchDetail)
def get_batch(
    batch_id: uuid.UUID,
    request: Request,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    batch = batch_service.get_batch(db, batch_id)
    authorize_model(db, batch.model, principal, write=False, request=request)
    return _detail(batch)


@router.post(
    "/batches/{batch_id}/reprocess", response_model=BatchRead, status_code=status.HTTP_202_ACCEPTED
)
def reprocess_batch(
    batch_id: uuid.UUID,
    background: BackgroundTasks,
    request: Request,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    batch = batch_service.get_batch(db, batch_id)
    authorize_model(db, batch.model, principal, write=True, request=request)
    batch = batch_service.prepare_reprocess(db, batch)
    audit_service.log_event(
        db,
        action="batch.reprocess",
        user=principal.user,
        resource_type="batch",
        resource_id=batch.id,
        request=request,
    )
    background.add_task(batch_service.process_batch, batch.id)
    return batch


@router.delete("/batches/{batch_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_batch(
    batch_id: uuid.UUID,
    request: Request,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    batch = batch_service.get_batch(db, batch_id)
    authorize_model(db, batch.model, principal, write=True, request=request)
    batch_service.delete_batch(db, batch)
    audit_service.log_event(
        db,
        action="batch.delete",
        user=principal.user,
        resource_type="batch",
        resource_id=batch_id,
        request=request,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/batches/{batch_id}/report", response_class=FileResponse, summary="Evidently HTML report"
)
def batch_report(
    batch_id: uuid.UUID,
    request: Request,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    batch = batch_service.get_batch(db, batch_id)
    authorize_model(db, batch.model, principal, write=False, request=request)
    if not batch.evidently_report_path:
        raise NotFoundError("No Evidently report is available for this batch.")
    path = storage.resolve(batch.evidently_report_path)
    if not path.exists():
        raise NotFoundError("The report file is missing from storage.")
    return FileResponse(path, media_type="text/html")


@router.get("/models/{model_id}/history", response_model=list[HistoryPoint])
def model_history(
    model_id: uuid.UUID,
    request: Request,
    limit: int = Query(30, ge=1, le=200),
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    model = authorize_model(
        db, model_service.get_model(db, model_id), principal, write=False, request=request
    )
    return history_service.model_history(db, model, limit)


@router.get("/models/{model_id}/columns/{column}/history", response_model=list[ColumnHistoryPoint])
def column_history(
    model_id: uuid.UUID,
    column: str,
    request: Request,
    scope: DriftScope = DriftScope.FEATURE,
    limit: int = Query(30, ge=1, le=200),
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    authorize_model(
        db, model_service.get_model(db, model_id), principal, write=False, request=request
    )
    return history_service.column_history(db, model_id, column, scope, limit)


@router.get("/models/{model_id}/compare", response_model=BatchComparison)
def compare_batches(
    model_id: uuid.UUID,
    batch_a: uuid.UUID,
    batch_b: uuid.UUID,
    request: Request,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    model = authorize_model(
        db, model_service.get_model(db, model_id), principal, write=False, request=request
    )
    return history_service.compare_batches(
        db, model, batch_service.get_batch(db, batch_a), batch_service.get_batch(db, batch_b)
    )


@router.get("/models/{model_id}/mitigation", response_model=MitigationPlan)
def mitigation_plan(
    model_id: uuid.UUID,
    request: Request,
    batch_id: uuid.UUID | None = None,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    """Explained, prioritised actions for the latest (or a chosen) analysed batch."""
    model = authorize_model(
        db, model_service.get_model(db, model_id), principal, write=False, request=request
    )
    return mitigation_service.build_plan(db, model, batch_id)


@router.get("/models/{model_id}/retrain-preview", response_model=RetrainPreview)
def retrain_preview(
    model_id: uuid.UUID,
    request: Request,
    batches: int = Query(3, ge=1, le=12),
    recent_weight: float = Query(2.0, gt=0, le=20),
    importance: bool = True,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    model = authorize_model(
        db, model_service.get_model(db, model_id), principal, write=False, request=request
    )
    _, preview = mitigation_service.build_retrain_frame(
        db, model, batches, recent_weight, importance
    )
    return preview


@router.get(
    "/models/{model_id}/retrain-dataset",
    response_class=RawResponse,
    summary="Download a drift-aware, weighted retraining set (CSV)",
)
def retrain_dataset(
    model_id: uuid.UUID,
    request: Request,
    batches: int = Query(3, ge=1, le=12),
    recent_weight: float = Query(2.0, gt=0, le=20),
    importance: bool = True,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    model = authorize_model(
        db, model_service.get_model(db, model_id), principal, write=False, request=request
    )
    frame, _ = mitigation_service.build_retrain_frame(db, model, batches, recent_weight, importance)
    filename = f"{model.name.lower().replace(' ', '_')}_retrain.csv"
    return RawResponse(
        mitigation_service.to_csv(frame),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
