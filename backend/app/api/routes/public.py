"""Endpoints that carry their own credential (a signed token) instead of a session."""

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.middleware import client_ip
from app.db.session import get_db
from app.services import audit
from app.services import retrain as retrain_service

router = APIRouter(tags=["retrain"])


@router.get(
    "/retrain/download",
    response_class=Response,
    summary="Single-use download of a retraining set (signed link from the webhook)",
)
def retrain_download(
    request: Request,
    token: str = Query(..., min_length=20, max_length=2048),
    db: Session = Depends(get_db),
):
    job, body, _ = retrain_service.redeem_download(db, token)
    audit.record(db, "retrain.download", resource=str(job.id), ip=client_ip(request))
    return Response(
        body,
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="retrain.csv"',
            "Cache-Control": "no-store",
        },
    )
