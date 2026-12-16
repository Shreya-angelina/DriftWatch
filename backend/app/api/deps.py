"""Authentication and role checks shared by every protected route."""

import uuid
from dataclasses import dataclass
from urllib.parse import urlsplit

from fastapi import Cookie, Depends, Header, Request
from sqlalchemy.orm import Session

from app.core import security
from app.core.config import settings
from app.core.errors import Forbidden, Unauthorized
from app.core.middleware import SAFE_METHODS
from app.db.session import get_db
from app.models import User, UserSession
from app.services import auth as auth_service

COOKIE_NAME = "dw_session"
ROLE_RANK = {"viewer": 0, "editor": 1, "admin": 2}


@dataclass
class Principal:
    role: str
    via: str  # session | api_key | anonymous
    email: str | None = None
    user: User | None = None
    session: UserSession | None = None

    @property
    def user_id(self) -> uuid.UUID | None:
        return self.user.id if self.user else None

    def at_least(self, role: str) -> bool:
        return ROLE_RANK[self.role] >= ROLE_RANK[role]


def origin_allowed(request: Request) -> bool:
    """Browsers always send Origin on cross-site writes; refuse any we do not recognise."""
    origin = request.headers.get("origin")
    if not origin:
        return True  # non-browser client; CSRF needs a browser
    if origin in settings.cors_origin_list:
        return True
    parts = urlsplit(origin)
    return parts.netloc == request.headers.get("host") and parts.scheme in {"http", "https"}


def current_principal(
    request: Request,
    db: Session = Depends(get_db),
    x_api_key: str | None = Header(default=None),
    x_csrf_token: str | None = Header(default=None),
    token: str | None = Cookie(default=None, alias=COOKIE_NAME),
) -> Principal:
    unsafe = request.method not in SAFE_METHODS
    if unsafe and not origin_allowed(request):
        raise Forbidden("Cross-origin request refused.")

    if settings.api_key and x_api_key and security.safe_equal(x_api_key, settings.api_key):
        principal = Principal(role="editor", via="api_key", email="api-key")
    elif token and (found := auth_service.resolve_session(db, token)):
        user, session = found
        if unsafe and not (x_csrf_token and security.safe_equal(x_csrf_token, session.csrf_token)):
            raise Forbidden("Missing or invalid CSRF token.")
        principal = Principal(user.role, "session", user.email, user, session)
    elif not settings.auth_enabled and not settings.api_key:
        principal = Principal(role="admin", via="anonymous", email="anonymous")  # dev only
    else:
        raise Unauthorized("Sign in to continue.")
    request.state.principal = principal
    return principal


def authorize(request: Request, principal: Principal = Depends(current_principal)) -> Principal:
    """Default policy: read = viewer, write = editor, delete = admin."""
    if request.method in SAFE_METHODS:
        needed = "viewer"
    elif request.method == "DELETE":
        needed = "admin"
    else:
        needed = "editor"
    if not principal.at_least(needed):
        raise Forbidden(f"This action needs the {needed} role.")
    return principal


def require_admin(principal: Principal = Depends(current_principal)) -> Principal:
    if not principal.at_least("admin") or principal.via == "api_key":
        raise Forbidden("This action needs the admin role.")
    return principal


def require_editor(principal: Principal = Depends(current_principal)) -> Principal:
    if not principal.at_least("editor"):
        raise Forbidden("This action needs the editor role.")
    return principal
