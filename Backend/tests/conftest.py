"""
tests/conftest.py
~~~~~~~~~~~~~~~~~
Shared pytest fixtures for unit and integration tests.
"""

from __future__ import annotations

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport

from aya_translation.clients.cache_client import LRUCacheBackend
from aya_translation.clients.cohere_client import CohereClient, TranslationResult


# ── Settings override ─────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def override_settings(monkeypatch):
    """Force test-safe settings before any test runs."""
    monkeypatch.setenv("COHERE_API_KEY", "test-api-key-12345")
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("LOG_FORMAT", "console")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("RUN_MIGRATIONS_ON_START", "true")
    # Clear lru_cache so settings are re-read with patched env
    from aya_translation.core.config import get_settings
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


# ── Mock Cohere Client ────────────────────────────────────────────────────────

class MockCohereClient:
    """A fake CohereClient that returns deterministic translations without calling Cohere."""

    def __init__(self):
        self._translations: dict[str, str] = {}
        self._should_fail = False
        self._fail_with = None

    def set_translation(self, source_text: str, translated: str) -> None:
        self._translations[source_text] = translated

    def set_failure(self, exc: Exception) -> None:
        self._should_fail = True
        self._fail_with = exc

    def is_api_key_present(self) -> bool:
        return True

    async def translate(self, source_text, source_lang, target_lang, model_key=None):
        if self._should_fail:
            raise self._fail_with
        translated = self._translations.get(source_text, f"[TRANSLATED: {source_text}]")
        return TranslationResult(
            translated_text=translated,
            model_used=model_key or "aya-23-35b",
            latency_ms=42,
        )


@pytest.fixture
def mock_cohere_client():
    return MockCohereClient()


@pytest.fixture
def cache_backend():
    c = LRUCacheBackend(max_size=100, ttl_seconds=3600)
    yield c
    c.clear()


# ── FastAPI test app ──────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def test_app(mock_cohere_client):
    """
    Return an httpx AsyncClient wired to the full FastAPI app.

    app.router.lifespan_context() triggers the complete startup/shutdown cycle
    (DB creation, singleton init, scheduler). ASGITransport alone does NOT fire
    lifespan events — this explicit wrapper is required.
    """
    from aya_translation.main import create_app

    application = create_app()

    async with application.router.lifespan_context(application):
        # Replace the real Cohere client with the mock AFTER startup
        # so all other state (DB engine, language service, etc.) is real.
        application.state.cohere_client = mock_cohere_client

        async with AsyncClient(
            transport=ASGITransport(app=application),
            base_url="http://test",
        ) as ac:
            yield ac
