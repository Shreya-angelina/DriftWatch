import uuid

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    Principal,
    authorize_model,
    get_current_principal,
    model_visibility_clause,
    require_writer,
)
from app.core.errors import NotFoundError
from app.core.security import ForbiddenError, decrypt_text
from app.db.session import get_db
from app.models.security import ModelAccess
from app.schemas.alerts import AlertRuleCreate, AlertRuleRead
from app.schemas.baselines import BaselineCreate, BaselineRead
from app.schemas.datasets import DatasetRead
from app.schemas.ml_models import ModelCreate, ModelRead, ModelSummary, ModelUpdate
from app.schemas.security import ModelAccessGrant, ModelAccessRead
from app.services import alerts as alert_service
from app.services import audit as audit_service
from app.services import auth as auth_service
from app.services import baselines as baseline_service
from app.services import datasets as dataset_service
from app.services import ml_models as model_service

router = APIRouter(prefix="/models", tags=["models"])


@router.post("", response_model=ModelRead, status_code=status.HTTP_201_CREATED)
def register_model(
    payload: ModelCreate,
    request: Request,
    principal: Principal = Depends(require_writer),
    db: Session = Depends(get_db),
):
    model = model_service.create_model(
        db, payload, owner_id=principal.user.id if principal.user else None
    )
    audit_service.log_event(
        db,
        action="model.create",
        user=principal.user,
        resource_type="model",
        resource_id=model.id,
        request=request,
        details={"name": model.name, "visibility": model.visibility.value},
    )
    return model


@router.get("", response_model=list[ModelSummary])
def list_models(
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    return model_service.list_summaries(db, model_visibility_clause(principal))


@router.get("/{model_id}", response_model=ModelSummary)
def get_model(
    model_id: uuid.UUID,
    request: Request,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    model = authorize_model(
        db, model_service.get_model(db, model_id), principal, write=False, request=request
    )
    return model_service.summarise(db, [model])[0]


@router.patch("/{model_id}", response_model=ModelRead)
def update_model(
    model_id: uuid.UUID,
    payload: ModelUpdate,
    request: Request,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    model = authorize_model(
        db, model_service.get_model(db, model_id), principal, write=True, request=request
    )
    updated = model_service.update_model(db, model, payload)
    audit_service.log_event(
        db,
        action="model.update",
        user=principal.user,
        resource_type="model",
        resource_id=updated.id,
        request=request,
    )
    return updated


@router.delete("/{model_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_model(
    model_id: uuid.UUID,
    request: Request,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    model = authorize_model(
        db, model_service.get_model(db, model_id), principal, write=True, request=request
    )
    model_service.delete_model(db, model)
    audit_service.log_event(
        db,
        action="model.delete",
        user=principal.user,
        resource_type="model",
        resource_id=model_id,
        request=request,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---- model access sharing


def _require_owner_or_admin(model, principal: Principal) -> None:
    if principal.is_admin or principal.auth_method in ("disabled", "legacy_api_key"):
        return
    if principal.user is None or model.owner_id != principal.user.id:
        raise ForbiddenError("Only the model owner or an administrator can manage access.")


@router.get("/{model_id}/access", response_model=list[ModelAccessRead])
def list_model_access(
    model_id: uuid.UUID,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    model = model_service.get_model(db, model_id)
    _require_owner_or_admin(model, principal)
    grants = list(
        db.scalars(
            select(ModelAccess)
            .where(ModelAccess.model_id == model.id)
            .order_by(ModelAccess.created_at.desc())
        )
    )
    return [
        ModelAccessRead(
            id=g.id,
            model_id=g.model_id,
            user_id=g.user_id,
            user_email=decrypt_text(g.user.email_encrypted),
            permission=g.permission,
            created_at=g.created_at,
        )
        for g in grants
    ]


@router.post(
    "/{model_id}/access", response_model=ModelAccessRead, status_code=status.HTTP_201_CREATED
)
def grant_model_access(
    model_id: uuid.UUID,
    payload: ModelAccessGrant,
    request: Request,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    model = model_service.get_model(db, model_id)
    _require_owner_or_admin(model, principal)
    target = auth_service.find_user_by_email(db, payload.email)
    if target is None or not target.is_active:
        raise NotFoundError("Target user not found.")
    existing = db.scalar(
        select(ModelAccess).where(
            ModelAccess.model_id == model.id, ModelAccess.user_id == target.id
        )
    )
    if existing:
        existing.permission = payload.permission
        grant = existing
    else:
        grant = ModelAccess(model_id=model.id, user_id=target.id, permission=payload.permission)
        db.add(grant)
    audit_service.log_event(
        db,
        action="access.grant",
        user=principal.user,
        resource_type="model",
        resource_id=model.id,
        request=request,
        details={"target_user_id": str(target.id), "permission": payload.permission.value},
        commit=False,
    )
    db.commit()
    db.refresh(grant)
    return ModelAccessRead(
        id=grant.id,
        model_id=grant.model_id,
        user_id=grant.user_id,
        user_email=decrypt_text(target.email_encrypted),
        permission=grant.permission,
        created_at=grant.created_at,
    )


@router.delete("/{model_id}/access/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_model_access(
    model_id: uuid.UUID,
    user_id: uuid.UUID,
    request: Request,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    model = model_service.get_model(db, model_id)
    _require_owner_or_admin(model, principal)
    grant = db.scalar(
        select(ModelAccess).where(ModelAccess.model_id == model.id, ModelAccess.user_id == user_id)
    )
    if grant is None:
        raise NotFoundError("Access grant not found.")
    db.delete(grant)
    audit_service.log_event(
        db,
        action="access.revoke",
        user=principal.user,
        resource_type="model",
        resource_id=model.id,
        request=request,
        details={"target_user_id": str(user_id)},
        commit=False,
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---- reference datasets


@router.get("/{model_id}/datasets", response_model=list[DatasetRead])
def list_datasets(
    model_id: uuid.UUID,
    request: Request,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    authorize_model(
        db, model_service.get_model(db, model_id), principal, write=False, request=request
    )
    return dataset_service.list_datasets(db, model_id)


@router.post(
    "/{model_id}/datasets", response_model=DatasetRead, status_code=status.HTTP_201_CREATED
)
def upload_dataset(
    model_id: uuid.UUID,
    request: Request,
    file: UploadFile = File(..., description="CSV or Parquet reference dataset"),
    ignore_columns: str = Form("", description="Comma-separated columns to exclude from drift"),
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    model = authorize_model(
        db, model_service.get_model(db, model_id), principal, write=True, request=request
    )
    ignored = {c.strip() for c in ignore_columns.split(",") if c.strip()}
    ds = dataset_service.create_dataset(db, model, file, ignored)
    audit_service.log_event(
        db,
        action="dataset.upload",
        user=principal.user,
        resource_type="dataset",
        resource_id=ds.id,
        request=request,
        details={"model_id": str(model.id), "row_count": ds.row_count},
    )
    return ds


# ---- baselines


@router.get("/{model_id}/baselines", response_model=list[BaselineRead])
def list_baselines(
    model_id: uuid.UUID,
    request: Request,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    authorize_model(
        db, model_service.get_model(db, model_id), principal, write=False, request=request
    )
    return [baseline_service.to_read(b) for b in baseline_service.list_baselines(db, model_id)]


@router.post(
    "/{model_id}/baselines", response_model=BaselineRead, status_code=status.HTTP_201_CREATED
)
def create_baseline(
    model_id: uuid.UUID,
    payload: BaselineCreate,
    request: Request,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    model = authorize_model(
        db, model_service.get_model(db, model_id), principal, write=True, request=request
    )
    bl = baseline_service.create_baseline(db, model, payload)
    audit_service.log_event(
        db,
        action="baseline.create",
        user=principal.user,
        resource_type="baseline",
        resource_id=bl.id,
        request=request,
        details={"model_id": str(model.id), "version": bl.version},
    )
    return baseline_service.to_read(bl)


# ---- alert rules


@router.get("/{model_id}/alert-rules", response_model=list[AlertRuleRead])
def list_alert_rules(
    model_id: uuid.UUID,
    request: Request,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    authorize_model(
        db, model_service.get_model(db, model_id), principal, write=False, request=request
    )
    return alert_service.list_rules(db, model_id)


@router.post(
    "/{model_id}/alert-rules", response_model=AlertRuleRead, status_code=status.HTTP_201_CREATED
)
def create_alert_rule(
    model_id: uuid.UUID,
    payload: AlertRuleCreate,
    request: Request,
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    authorize_model(
        db, model_service.get_model(db, model_id), principal, write=True, request=request
    )
    rule = alert_service.create_rule(db, model_id, payload)
    audit_service.log_event(
        db,
        action="alert_rule.create",
        user=principal.user,
        resource_type="alert_rule",
        resource_id=rule.id,
        request=request,
        details={"model_id": str(model_id)},
    )
    return rule
