import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import Principal, require_admin
from app.db.session import get_db
from app.models import AuditEvent
from app.schemas.auth import AuditRead, UserCreate, UserRead, UserUpdate
from app.services import auth as auth_service

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/users", response_model=list[UserRead])
def list_users(db: Session = Depends(get_db)):
    return auth_service.list_users(db)


@router.post("/users", response_model=UserRead, status_code=201)
def create_user(body: UserCreate, db: Session = Depends(get_db)):
    return auth_service.create_user(db, body.email, body.password, body.role)


@router.patch("/users/{user_id}", response_model=UserRead)
def update_user(
    user_id: uuid.UUID,
    body: UserUpdate,
    principal: Principal = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = auth_service.get_user(db, user_id)
    return auth_service.update_user(
        db,
        user,
        acting=principal.user,
        role=body.role,
        is_active=body.is_active,
        password=body.password,
    )


@router.delete("/users/{user_id}", status_code=204)
def delete_user(
    user_id: uuid.UUID, principal: Principal = Depends(require_admin), db: Session = Depends(get_db)
):
    auth_service.delete_user(db, auth_service.get_user(db, user_id), acting=principal.user)
    return Response(status_code=204)


@router.get("/audit", response_model=list[AuditRead])
def audit_log(
    action: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(AuditEvent).order_by(AuditEvent.at.desc()).limit(limit).offset(offset)
    if action:
        stmt = stmt.where(AuditEvent.action == action)
    return list(db.scalars(stmt))
