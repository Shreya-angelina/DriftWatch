from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import COOKIE_NAME, Principal, current_principal, origin_allowed
from app.core import security
from app.core.config import settings
from app.core.errors import Forbidden, Unauthorized, ValidationFailed
from app.core.middleware import client_ip
from app.db.session import get_db
from app.schemas.auth import LoginRequest, PasswordChange, SessionInfo, UserRead
from app.services import audit
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _info(principal: Principal) -> SessionInfo:
    return SessionInfo(
        auth_required=settings.auth_enabled or bool(settings.api_key),
        user=UserRead.model_validate(principal.user) if principal.user else None,
        role=principal.role,
        csrf_token=principal.session.csrf_token if principal.session else None,
    )


@router.post("/login", response_model=SessionInfo)
def login(body: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    if not origin_allowed(request):
        raise Forbidden("Cross-origin request refused.")
    ip = client_ip(request)
    user = auth_service.authenticate(db, body.email, body.password, ip)
    token, session = auth_service.create_session(db, user, ip, request.headers.get("user-agent"))
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=int(settings.session_ttl_hours * 3600),
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,  # type: ignore[arg-type]
        path="/",
    )
    audit.record(db, "auth.login", user_id=user.id, email=user.email, ip=ip)
    return SessionInfo(
        auth_required=True,
        user=UserRead.model_validate(user),
        role=user.role,  # type: ignore[arg-type]
        csrf_token=session.csrf_token,
    )


@router.get("/me", response_model=SessionInfo)
def me(principal: Principal = Depends(current_principal)):
    """401 when a sign-in is required and missing; the SPA uses that to show the login page."""
    return _info(principal)


@router.post("/logout", status_code=204)
def logout(
    request: Request,
    response: Response,
    principal: Principal = Depends(current_principal),
    db: Session = Depends(get_db),
):
    if principal.session:
        auth_service.revoke_session(db, principal.session)
        audit.record(
            db,
            "auth.logout",
            user_id=principal.user_id,
            email=principal.email,
            ip=client_ip(request),
        )
    response.delete_cookie(COOKIE_NAME, path="/")
    response.status_code = 204
    return response


@router.post("/change-password", status_code=204)
def change_password(
    body: PasswordChange,
    request: Request,
    principal: Principal = Depends(current_principal),
    db: Session = Depends(get_db),
):
    user = principal.user
    if user is None:
        raise ValidationFailed("Only signed-in users have a password.")
    if not security.verify_password(user.password_hash, body.current_password):
        audit.record(
            db, "auth.password", user_id=user.id, email=user.email, outcome="fail",
            ip=client_ip(request),
        )  # fmt: skip
        raise Unauthorized("Current password is incorrect.")
    security.check_password_policy(body.new_password, user.email)
    user.password_hash = security.hash_password(body.new_password)
    auth_service.revoke_all(db, user.id, keep=principal.session.id if principal.session else None)
    db.commit()
    audit.record(db, "auth.password", user_id=user.id, email=user.email, ip=client_ip(request))
    return Response(status_code=204)
