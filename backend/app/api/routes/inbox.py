from dataclasses import asdict

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import Principal, require_admin
from app.core.config import settings
from app.db.session import get_db
from app.services import inbox as inbox_service

router = APIRouter(prefix="/inbox", tags=["inbox"])


@router.get("", summary="Inbox location and polling state")
def inbox_status(_: Principal = Depends(require_admin)):
    return {
        "enabled": settings.inbox_enabled,
        "path": str(settings.inbox_path),
        "poll_seconds": settings.inbox_poll_seconds,
    }


@router.post("/scan", summary="Ingest waiting inbox files now")
def scan_now(_: Principal = Depends(require_admin), db: Session = Depends(get_db)):
    return [asdict(r) for r in inbox_service.scan_inbox(db)]
