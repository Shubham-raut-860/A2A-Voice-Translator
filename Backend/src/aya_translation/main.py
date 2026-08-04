"""
main.py
~~~~~~~
FastAPI application factory.

create_app() is the single entry point for:
  - Lifespan (startup/shutdown of singletons)
  - Middleware registration (CORS, request ID, access log)
  - Exception handler registration
  - Router mounting
  - Rate limiter wiring

The app object is created at module level so uvicorn can find it.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import AsyncGenerator

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from aya_translation.api.health import router as health_router
from aya_translation.api.v1.router import router as v1_router
from aya_translation.clients.cache_client import create_cache_backend
from aya_translation.clients.cohere_client import CohereClient
from aya_translation.core.config import get_settings
from aya_translation.core.exceptions import AyaTranslationError
from aya_translation.core.logging import set_request_id, setup_logging
from aya_translation.db.engine import create_engine, create_session_factory
from aya_translation.db.models import Base
from aya_translation.services.language_service import LanguageService

logger = structlog.get_logger(__name__)


# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Manage application lifecycle.

    Startup:
      1. Setup logging
      2. Load config
      3. Initialize DB engine + run migrations if configured
      4. Create singletons (Cohere client, cache, language service)
      5. Start background purge scheduler

    Shutdown:
      1. Stop scheduler
      2. Dispose DB engine (close connection pool)
    """
    settings = get_settings()

    # 1. Logging — must be first
    setup_logging(log_level=settings.log_level, log_format=settings.log_format)

    logger.info(
        "application_starting",
        environment=settings.environment,
        database_dialect="sqlite" if "sqlite" in settings.database_url else "postgresql",
    )

    # 2. Database engine
    engine = create_engine(settings.database_url)
    session_factory = create_session_factory(engine)

    # 3. Create tables (dev convenience) or run Alembic migrations
    if settings.run_migrations_on_start:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("database_tables_created_or_verified")

    # 4. Singletons
    cohere_client = CohereClient(
        api_key=settings.cohere_api_key,
        default_model=settings.cohere_default_model,
        timeout_s=settings.cohere_timeout_s,
        max_retries=settings.cohere_max_retries,
    )

    cache_backend = create_cache_backend(
        backend=settings.cache_backend,
        max_size=settings.cache_max_size,
        ttl_seconds=settings.cache_ttl_seconds,
        redis_url=settings.redis_url,
    )

    language_service = LanguageService(
        config_path=settings.languages_config_full_path
    )

    # Store on app.state for injection via Depends()
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.cohere_client = cohere_client
    app.state.cache_backend = cache_backend
    app.state.language_service = language_service

    # 5. Background scheduler (purge worker)
    scheduler = _start_scheduler(session_factory, settings)

    logger.info("application_started", pair_count=len(language_service.get_all_pairs()))

    yield  # ── Application running ───────────────────────────────────────────

    # Shutdown
    logger.info("application_shutting_down")
    scheduler.shutdown(wait=False)
    await engine.dispose()
    logger.info("application_stopped")


def _start_scheduler(session_factory, settings):
    """Start APScheduler for background maintenance tasks."""
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    from aya_translation.workers.purge_worker import purge_old_jobs

    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        purge_old_jobs,
        trigger="interval",
        hours=24,
        kwargs={
            "session_factory": session_factory,
            "retention_days": settings.history_retention_days,
        },
        id="purge_old_jobs",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("scheduler_started", job_count=len(scheduler.get_jobs()))
    return scheduler


# ── App factory ───────────────────────────────────────────────────────────────

def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="Cohere Aya Translation Service",
        description=(
            "Production-grade translation API using Cohere Aya models. "
            "Supports Indian language ↔ English translation with history and batch support."
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # ── Middleware (order matters — applied last-to-first) ────────────────────

    # 1. CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    # 2. Request ID + access log middleware
    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        import time
        request_id = request.headers.get("X-Request-Id") or set_request_id()
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)

        start = time.perf_counter()
        response = await call_next(request)
        latency_ms = int((time.perf_counter() - start) * 1000)

        response.headers["X-Request-Id"] = request_id
        logger.info(
            "request_completed",
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            latency_ms=latency_ms,
        )
        return response

    # ── Exception handlers ────────────────────────────────────────────────────

    @app.exception_handler(AyaTranslationError)
    async def domain_exception_handler(request: Request, exc: AyaTranslationError):
        from aya_translation.api.v1.schemas.common import ErrorEnvelope
        from aya_translation.core.logging import get_request_id

        headers = {}
        if hasattr(exc, "retry_after"):
            headers["Retry-After"] = str(exc.retry_after)

        return JSONResponse(
            status_code=exc.http_status,
            content=ErrorEnvelope(
                request_id=get_request_id(),
                code=exc.error_code,
                message=exc.message,
                detail=exc.detail,
            ).model_dump(),
            headers=headers,
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        from aya_translation.api.v1.schemas.common import ErrorEnvelope
        from aya_translation.core.logging import get_request_id

        logger.error("unhandled_exception", error=str(exc), exc_info=True)
        return JSONResponse(
            status_code=500,
            content=ErrorEnvelope(
                request_id=get_request_id(),
                code="INTERNAL_ERROR",
                message="An unexpected error occurred. Please try again.",
                detail=None,   # never expose stack traces to clients
            ).model_dump(),
        )

    # ── Rate limiter ──────────────────────────────────────────────────────────
    from slowapi import Limiter, _rate_limit_exceeded_handler
    from slowapi.errors import RateLimitExceeded
    from slowapi.util import get_remote_address

    def _get_client_key(request: Request) -> str:
        """Rate limit key: X-Client-Id if present, else IP address."""
        return request.headers.get("X-Client-Id") or get_remote_address(request)

    limiter = Limiter(key_func=_get_client_key)
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    # ── Routers ───────────────────────────────────────────────────────────────
    app.include_router(health_router)
    app.include_router(
        v1_router,
        prefix=settings.api_v1_prefix,
        dependencies=[],
    )

    return app


# ── Entry point ───────────────────────────────────────────────────────────────
app = create_app()
