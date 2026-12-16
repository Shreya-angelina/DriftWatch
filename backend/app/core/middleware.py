"""Security headers, request limits, rate limiting and write auditing."""

import logging
import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings
from app.core.errors import _envelope

logger = logging.getLogger(__name__)

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
_BODY_SLACK = 1024 * 1024  # multipart framing and JSON overhead on top of MAX_UPLOAD_MB


def client_ip(request: Request) -> str:
    """Socket peer, or the Nth X-Forwarded-For hop from the right when behind trusted proxies."""
    hops = settings.trusted_proxy_count
    if hops > 0:
        forwarded = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p]
        if len(forwarded) >= hops:
            return forwarded[-hops][:45]
    return (request.client.host if request.client else "unknown")[:45]


class SecurityHeaders(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        h = response.headers
        h["X-Content-Type-Options"] = "nosniff"
        h["X-Frame-Options"] = "DENY"
        h["Referrer-Policy"] = "no-referrer"
        h["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()"
        h["Cross-Origin-Resource-Policy"] = "same-site"
        if request.url.path.endswith("/report") and response.status_code == 200:
            # The Evidently report embeds data values; run it in an opaque origin so a hostile
            # value could never reach the session or the API.
            h["Content-Security-Policy"] = (
                "sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline'; "
                "style-src 'unsafe-inline'; img-src data:; font-src data:; connect-src 'none'"
            )
        elif not request.url.path.startswith("/docs"):
            h["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        if not request.url.path.endswith("/report"):
            h["Cache-Control"] = "no-store"
        if settings.cookie_secure:
            h["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


_HITS: dict[tuple[str, str], deque[float]] = defaultdict(deque)


def reset_rate_limits() -> None:
    _HITS.clear()


class RequestLimits(BaseHTTPMiddleware):
    """Reject oversized bodies early and rate-limit per client IP (in-memory, per process)."""

    def __init__(self, app):
        super().__init__(app)
        self._hits = _HITS
        self._last_sweep = time.monotonic()

    def _allow(self, ip: str, bucket: str, limit: int) -> bool:
        now = time.monotonic()
        if now - self._last_sweep > 300:  # drop idle clients so memory stays bounded
            for key in [k for k, q in self._hits.items() if not q or now - q[-1] > 120]:
                del self._hits[key]
            self._last_sweep = now
        q = self._hits[(ip, bucket)]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        ip = client_ip(request)
        is_health = "/health" in path
        if not is_health:
            length = request.headers.get("content-length")
            if (
                length
                and length.isdigit()
                and int(length) > settings.max_upload_bytes + _BODY_SLACK
            ):
                return _envelope(413, "payload_too_large", "Request body is too large.")
            if not self._allow(ip, "all", settings.rate_limit_per_minute):
                return self._limited()
            if path.endswith("/auth/login") and not self._allow(
                ip, "login", settings.login_rate_per_minute
            ):
                return self._limited()
            if request.method == "POST" and request.headers.get("content-type", "").startswith(
                "multipart/"
            ):
                if not self._allow(ip, "upload", settings.upload_rate_per_minute):
                    return self._limited()
        return await call_next(request)

    @staticmethod
    def _limited() -> JSONResponse:
        response = _envelope(429, "rate_limited", "Too many requests. Slow down and retry.")
        response.headers["Retry-After"] = "60"
        return response


class WriteAudit(BaseHTTPMiddleware):
    """One audit row per state-changing call: who, what route, outcome. Never the body."""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        if request.method in SAFE_METHODS or response.status_code == 404:
            return response
        principal = getattr(request.state, "principal", None)
        route = request.scope.get("route")
        path = getattr(route, "path", None) or request.url.path
        if "/auth/" in path:  # login/logout are audited explicitly with richer context
            return response
        from app.db import session as db_session
        from app.services import audit

        with db_session.SessionLocal() as db:
            audit.record(
                db,
                "api.write",
                user_id=getattr(principal, "user_id", None),
                email=getattr(principal, "email", None),
                resource=f"{request.method} {path}",
                outcome="ok" if response.status_code < 400 else f"http_{response.status_code}",
                ip=client_ip(request),
            )
        return response
