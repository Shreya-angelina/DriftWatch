import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.db import session as db_session
from app.db.init_db import init_db
from app.db.session import engine
from app.services import auth as auth_service
from app.services import inbox as inbox_service

logger = logging.getLogger(__name__)


def _scan_once() -> None:
    with db_session.SessionLocal() as db:
        for result in inbox_service.scan_inbox(db):
            logger.info("Inbox %s: %s (%s)", result.status, result.file, result.model)


async def _inbox_loop() -> None:
    settings.inbox_path.mkdir(parents=True, exist_ok=True)
    logger.info("Inbox watching %s every %.0fs", settings.inbox_path, settings.inbox_poll_seconds)
    while True:
        try:
            await run_in_threadpool(_scan_once)
        except Exception:  # noqa: BLE001 - keep the watcher alive
            logger.exception("Inbox scan failed")
        await asyncio.sleep(settings.inbox_poll_seconds)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    configure_logging(settings.log_level)
    for warning in settings.validate_security_settings():
        logger.warning("Security config: %s", warning)
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    await run_in_threadpool(init_db, settings.db_init_max_attempts, settings.db_init_retry_seconds)
    with db_session.SessionLocal() as db:
        auth_service.bootstrap_admin_if_configured(db)
    logger.info("%s %s ready (%s)", settings.app_name, settings.app_version, settings.environment)
    watcher = asyncio.create_task(_inbox_loop()) if settings.inbox_enabled else None
    yield
    if watcher:
        watcher.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await watcher
    engine.dispose()


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach OWASP-recommended security headers to every HTTP response."""

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        path = request.url.path
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        if settings.is_hsts_enabled:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        if path.startswith(f"{settings.api_prefix}/auth") or path.startswith(
            f"{settings.api_prefix}/privacy"
        ):
            response.headers.setdefault("Cache-Control", "no-store")

        if path.endswith("/report"):
            response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
            response.headers.setdefault(
                "Content-Security-Policy",
                "default-src 'self' 'unsafe-inline' 'unsafe-eval' data: blob:; frame-ancestors 'self'",
            )
        elif not path.startswith("/docs") and not path.startswith("/redoc"):
            response.headers.setdefault("X-Frame-Options", "DENY")
            response.headers.setdefault(
                "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"
            )
        return response


def create_app() -> FastAPI:
    app = FastAPI(
        title=f"{settings.app_name} API",
        version=settings.app_version,
        description="AI model reliability monitoring: drift, performance and alerting.",
        docs_url="/docs" if settings.is_docs_enabled else None,
        redoc_url="/redoc" if settings.is_docs_enabled else None,
        openapi_url=f"{settings.api_prefix}/openapi.json" if settings.is_docs_enabled else None,
        lifespan=lifespan,
    )
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-API-Key", "X-CSRF-Token"],
        expose_headers=["Content-Disposition"],
    )
    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_prefix)
    return app


app = create_app()
