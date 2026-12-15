"""Authentication, session management, and personal API keys."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    ACCESS_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
    Principal,
    _verify_csrf,
    get_current_principal,
    require_user,
)
from app.core.config import settings
from app.core.errors import Unauthorized
from app.core.security import auth_rate_limiter, decode_token
from app.db.session import get_db
from app.models.security import APIKey, User
from app.schemas.security import (
    APIKeyCreate,
    APIKeyCreated,
    APIKeyRead,
    AuthStatusResponse,
    LoginRequest,
    PasswordChangeRequest,
    RegisterRequest,
    UserRead,
)
from app.services import audit as audit_service
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _rate_limit_key(request: Request, action: str) -> str:
    ip = audit_service._client_ip(request) or "unknown"
    return f"{action}:{ip}"


def _set_auth_cookies(
    response: Response, access_token: str, refresh_token: str, csrf_token: str
) -> None:
    secure = settings.is_cookie_secure
    samesite = settings.cookie_samesite
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=True,
        secure=secure,
        samesite=samesite,
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=secure,
        samesite=samesite,
        max_age=settings.refresh_token_expire_days * 86400,
        path=f"{settings.api_prefix}/auth",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        secure=secure,
        samesite=samesite,
        max_age=settings.refresh_token_expire_days * 86400,
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE_NAME, path="/")
    response.delete_cookie(REFRESH_COOKIE_NAME, path=f"{settings.api_prefix}/auth")
    response.delete_cookie(CSRF_COOKIE_NAME, path="/")


@router.get("/status", response_model=AuthStatusResponse)
def auth_status(request: Request, db: Session = Depends(get_db)) -> AuthStatusResponse:
    user_read: UserRead | None = None
    token = request.cookies.get(ACCESS_COOKIE_NAME)
    if not token:
        auth = request.headers.get("authorization", "")
        if auth.lower().startswith("bearer "):
            token = auth[7:].strip()
    if token:
        try:
            payload = decode_token(token, expected_type="access")
            user = db.get(User, uuid.UUID(payload["sub"]))
            if user and user.is_active:
                user_read = auth_service.user_to_read(user)
        except Exception:
            user_read = None

    return AuthStatusResponse(
        auth_required=settings.auth_required,
        allow_self_registration=settings.allow_self_registration,
        authenticated=user_read is not None,
        user=user_read,
    )


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> UserRead:
    auth_rate_limiter.check(
        _rate_limit_key(request, "register"),
        settings.rate_limit_auth_requests,
        settings.rate_limit_window_seconds,
    )
    user, access_token, refresh_token, csrf_token = auth_service.register_user(
        db, payload, request
    )
    _set_auth_cookies(response, access_token, refresh_token, csrf_token)
    return auth_service.user_to_read(user)


@router.post("/login", response_model=UserRead)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> UserRead:
    auth_rate_limiter.check(
        _rate_limit_key(request, "login"),
        settings.rate_limit_auth_requests,
        settings.rate_limit_window_seconds,
    )
    user, access_token, refresh_token, csrf_token = auth_service.authenticate_user(
        db, payload, request
    )
    _set_auth_cookies(response, access_token, refresh_token, csrf_token)
    return auth_service.user_to_read(user)


@router.post("/refresh", response_model=UserRead)
def refresh(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> UserRead:
    auth_rate_limiter.check(
        _rate_limit_key(request, "refresh"),
        settings.rate_limit_auth_requests * 2,
        settings.rate_limit_window_seconds,
    )
    _verify_csrf(request)
    refresh_token = request.cookies.get(REFRESH_COOKIE_NAME)
    if not refresh_token:
        raise Unauthorized("Missing refresh token.")
    user, access_token, new_refresh, csrf_token = auth_service.refresh_session(
        db, refresh_token, request
    )
    _set_auth_cookies(response, access_token, new_refresh, csrf_token)
    return auth_service.user_to_read(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> Response:
    if request.cookies.get(ACCESS_COOKIE_NAME):
        _verify_csrf(request)
    refresh_token = request.cookies.get(REFRESH_COOKIE_NAME)
    user: User | None = None
    token = request.cookies.get(ACCESS_COOKIE_NAME)
    if token:
        try:
            payload = decode_token(token, expected_type="access")
            user = db.get(User, uuid.UUID(payload["sub"]))
        except Exception:
            user = None
    auth_service.logout_session(db, refresh_token, user, request)
    _clear_auth_cookies(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
def logout_all(
    request: Request,
    response: Response,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
) -> Response:
    auth_service.revoke_all_sessions(db, user, request)
    _clear_auth_cookies(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserRead)
def me(user: User = Depends(require_user)) -> UserRead:
    return auth_service.user_to_read(user)


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    response: Response,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
) -> Response:
    auth_service.change_password(db, user, payload, request)
    _clear_auth_cookies(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/api-keys", response_model=list[APIKeyRead])
def list_api_keys(
    principal: Principal = Depends(get_current_principal),
    db: Session = Depends(get_db),
) -> list[APIKeyRead]:
    if principal.user is None:
        return []
    keys = list(
        db.scalars(
            select(APIKey)
            .where(APIKey.user_id == principal.user.id)
            .order_by(APIKey.created_at.desc())
        )
    )
    return [
        APIKeyRead(
            id=k.id,
            name=k.name,
            key_prefix=k.key_prefix,
            scopes=k.scopes,
            expires_at=k.expires_at,
            last_used_at=k.last_used_at,
            revoked_at=k.revoked_at,
            created_at=k.created_at,
        )
        for k in keys
    ]


@router.post("/api-keys", response_model=APIKeyCreated, status_code=status.HTTP_201_CREATED)
def create_api_key(
    payload: APIKeyCreate,
    request: Request,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
) -> APIKeyCreated:
    record, raw_key = auth_service.create_user_api_key(db, user, payload, request)
    return APIKeyCreated(
        id=record.id,
        name=record.name,
        key_prefix=record.key_prefix,
        scopes=record.scopes,
        expires_at=record.expires_at,
        last_used_at=record.last_used_at,
        revoked_at=record.revoked_at,
        created_at=record.created_at,
        secret_key=raw_key,
    )


@router.delete("/api-keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_api_key(
    key_id: uuid.UUID,
    request: Request,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
) -> Response:
    auth_service.revoke_user_api_key(db, user, key_id, request)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
