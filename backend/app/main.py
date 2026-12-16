import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestLimits, SecurityHeaders, WriteAudit
from app.db import session as db_session
from app.db.init_db import init_db
from app.db.session import engine
from app.services import audit as audit_service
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


def _housekeeping() -> None:
    with db_session.SessionLocal() as db:
        auth_service.purge_expired_sessions(db)
        removed = audit_service.purge_old(db)
        if removed:
            logger.info(
                "Purged %d audit rows older than %d days", removed, settings.audit_retention_days
            )


async def _housekeeping_loop() -> None:
    while True:
        try:
            await run_in_threadpool(_housekeeping)
        except Exception:  # noqa: BLE001
            logger.exception("Housekeeping failed")
        await asyncio.sleep(24 * 3600)


def _bootstrap() -> None:
    with db_session.SessionLocal() as db:
        auth_service.bootstrap_admin(db)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    configure_logging(settings.log_level)
    if settings.is_production:
        problems = settings.production_problems()
        if problems:  # refuse to run insecurely rather than warn and carry on
            raise RuntimeError("Unsafe production configuration: " + "; ".join(problems))
    elif not settings.auth_enabled:
        logger.warning("AUTH_ENABLED=false: the API is open to anyone who can reach it.")
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    await run_in_threadpool(init_db, settings.db_init_max_attempts, settings.db_init_retry_seconds)
    logger.info("%s %s ready (%s)", settings.app_name, settings.app_version, settings.environment)
    await run_in_threadpool(_bootstrap)
    watcher = asyncio.create_task(_inbox_loop()) if settings.inbox_enabled else None
    housekeeping = asyncio.create_task(_housekeeping_loop())
    yield
    housekeeping.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await housekeeping
    if watcher:
        watcher.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await watcher
    engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(
        title=f"{settings.app_name} API",
        version=settings.app_version,
        description="AI model reliability monitoring: drift, performance and alerting.",
        docs_url="/docs" if settings.docs_enabled and not settings.is_production else None,
        redoc_url=None,
        openapi_url=(
            f"{settings.api_prefix}/openapi.json"
            if settings.docs_enabled and not settings.is_production
            else None
        ),
        lifespan=lifespan,
    )
    # Added innermost-first: headers wrap everything, so even 429/403 replies carry them.
    app.add_middleware(WriteAudit)
    app.add_middleware(RequestLimits)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Content-Type", "X-CSRF-Token", "X-API-Key"],
        max_age=600,
    )
    if settings.allowed_host_list not in ([], ["*"]):
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_host_list)
    app.add_middleware(SecurityHeaders)
    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_prefix)
    return app


app = create_app()
