"""
core/dependencies.py
~~~~~~~~~~~~~~~~~~~~
FastAPI dependency factories (Depends() providers).

All injectable singletons are stored on app.state during lifespan startup
and retrieved here via Request.app.state — avoiding module-level globals.

Singletons (created once in lifespan, shared across requests):
  - Settings
  - CohereClient
  - CacheBackend
  - LanguageService
  - AsyncEngine (DB)

Per-request (created fresh per request, using FastAPI DI):
  - AsyncSession
  - TranslationJobRepository
  - TranslationService
  - HistoryService
"""

from __future__ import annotations

from typing import AsyncGenerator

import structlog
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from aya_translation.core.config import Settings, get_settings

logger = structlog.get_logger(__name__)


# ── Settings ──────────────────────────────────────────────────────────────────

def get_settings_dep() -> Settings:
    """Return the singleton Settings instance."""
    return get_settings()


# ── Cohere Client ─────────────────────────────────────────────────────────────

def get_cohere_client(request: Request):  # type: ignore[return]
    """Return the singleton CohereClient from app state."""
    return request.app.state.cohere_client


# ── Cache Backend ─────────────────────────────────────────────────────────────

def get_cache_backend(request: Request):  # type: ignore[return]
    """Return the singleton CacheBackend from app state."""
    return request.app.state.cache_backend


# ── Language Service ──────────────────────────────────────────────────────────

def get_language_service(request: Request):  # type: ignore[return]
    """Return the singleton LanguageService from app state."""
    return request.app.state.language_service


# ── Database Session ──────────────────────────────────────────────────────────

async def get_db_session(request: Request) -> AsyncGenerator[AsyncSession, None]:
    """
    Yield a per-request async SQLAlchemy session.

    The session is committed on clean exit and rolled back on exception.
    """
    session_factory = request.app.state.session_factory
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# ── Repository ────────────────────────────────────────────────────────────────

def get_translation_repository(
    session: AsyncSession = Depends(get_db_session),
):
    """Return a per-request TranslationJobRepository."""
    from aya_translation.db.repository import TranslationJobRepository  # avoid circular

    return TranslationJobRepository(session=session)


# ── Services ──────────────────────────────────────────────────────────────────

def get_translation_service(
    request: Request,
    settings: Settings = Depends(get_settings_dep),
    repository=Depends(get_translation_repository),
):
    """Return a per-request TranslationService with all dependencies wired."""
    from aya_translation.services.translation_service import TranslationService  # avoid circular

    return TranslationService(
        settings=settings,
        cohere_client=request.app.state.cohere_client,
        cache_backend=request.app.state.cache_backend,
        language_service=request.app.state.language_service,
        repository=repository,
    )


def get_history_service(
    settings: Settings = Depends(get_settings_dep),
    repository=Depends(get_translation_repository),
):
    """Return a per-request HistoryService."""
    from aya_translation.services.history_service import HistoryService  # avoid circular

    return HistoryService(settings=settings, repository=repository)
