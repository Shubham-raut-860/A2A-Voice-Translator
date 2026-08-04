"""
services/translation_service.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
The central orchestrator for all translation requests.

This service owns the complete "translate one item" and "translate batch"
flows. API routes call this service — nothing else.

Orchestration flow (single item):
  1. Validate language pair (LanguageService)
  2. Resolve model key (config or request override)
  3. Check cache (unless ephemeral)
  4. Call CohereClient (on cache miss)
  5. Write cache entry (unless ephemeral)
  6. Persist TranslationJob (unless ephemeral) — graceful on DB failure
  7. Return result

Batch:
  - Items are processed concurrently with a semaphore (BATCH_CONCURRENCY).
  - Per-item failures do NOT abort the batch.
  - Each item goes through the full single-item flow independently.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone

import structlog

from aya_translation.clients.cache_client import CacheBackend, build_cache_key
from aya_translation.clients.cohere_client import CohereClient
from aya_translation.core.config import Settings
from aya_translation.core.exceptions import (
    AyaTranslationError,
    BatchLimitExceededError,
    DatabaseUnavailableError,
    TextTooLongError,
)
from aya_translation.core.logging import safe_snippet
from aya_translation.db.models import TranslationJob
from aya_translation.db.repository import TranslationJobRepository
from aya_translation.services.language_service import LanguageService

logger = structlog.get_logger(__name__)


class TranslationService:
    """
    Orchestrates cache, Cohere, and DB for translation requests.

    One instance is created per request (via DI) — stateless after __init__.
    """

    def __init__(
        self,
        settings: Settings,
        cohere_client: CohereClient,
        cache_backend: CacheBackend,
        language_service: LanguageService,
        repository: TranslationJobRepository,
    ) -> None:
        self._settings = settings
        self._cohere = cohere_client
        self._cache = cache_backend
        self._langs = language_service
        self._repo = repository

    # ── Single translation ────────────────────────────────────────────────────

    async def translate(
        self,
        source_text: str,
        source_lang: str,
        target_lang: str,
        model_key: str | None = None,
        ephemeral: bool = False,
        client_id: str | None = None,
    ) -> dict:
        """
        Translate a single text. Returns a dict matching TranslateResponse schema.

        Raises domain exceptions on validation or upstream errors.
        """
        # ── 1. Validate inputs ────────────────────────────────────────────────
        source_text = source_text.strip()
        if not source_text:
            from aya_translation.core.exceptions import ValidationError
            raise ValidationError("source_text cannot be blank")

        if len(source_text) > self._settings.max_chars_per_request:
            raise TextTooLongError(
                f"source_text exceeds {self._settings.max_chars_per_request} character limit",
                detail={"char_count": len(source_text), "limit": self._settings.max_chars_per_request},
            )

        # ── 2. Resolve model key ──────────────────────────────────────────────
        lang_pair = self._langs.get_pair(source_lang, target_lang)  # raises if unsupported
        if model_key:
            self._langs.validate_model_key(model_key)
            resolved_model = model_key
        else:
            resolved_model = lang_pair.model_key

        # ── 3. Cache lookup ───────────────────────────────────────────────────
        cache_key = build_cache_key(source_text, source_lang, target_lang, resolved_model)
        cached_text: str | None = None

        if not ephemeral:
            cached_text = self._cache.get(cache_key)

        if cached_text is not None:
            logger.info(
                "translation_cache_hit",
                source_lang=source_lang,
                target_lang=target_lang,
                model=resolved_model,
            )
            return self._build_response(
                job_id=None,        # cached hits don't generate new job_id
                translated_text=cached_text,
                source_lang=source_lang,
                target_lang=target_lang,
                model_used=resolved_model,
                latency_ms=0,
                cached=True,
            )

        # ── 4. Call Cohere ────────────────────────────────────────────────────
        result = await self._cohere.translate(
            source_text=source_text,
            source_lang=source_lang,
            target_lang=target_lang,
            model_key=resolved_model,
        )

        # ── 5. Write cache ────────────────────────────────────────────────────
        if not ephemeral:
            self._cache.set(
                key=cache_key,
                value=result.translated_text,
                ttl_seconds=self._settings.cache_ttl_seconds,
            )

        # ── 6. Persist job ────────────────────────────────────────────────────
        job_id: str | None = None
        persist_warning: str | None = None

        if not ephemeral:
            job_id = str(uuid.uuid4())
            snippet_len = self._settings.snippet_max_length
            job = TranslationJob(
                id=job_id,
                created_at=datetime.now(timezone.utc),
                source_lang=source_lang,
                target_lang=target_lang,
                model_key=resolved_model,
                source_snippet=source_text[:snippet_len],
                translated_snippet=result.translated_text[:snippet_len],
                char_count=len(source_text),
                latency_ms=result.latency_ms,
                cached=False,
                status="success",
                client_id=client_id,
            )
            try:
                await self._repo.insert(job)
            except Exception as exc:
                # Graceful degradation: DB failure does not fail the translation
                persist_warning = "translation_succeeded_but_history_unavailable"
                job_id = None
                logger.warning(
                    "db_persist_failed",
                    error=str(exc),
                    source_lang=source_lang,
                    target_lang=target_lang,
                )

        # ── 7. Return ─────────────────────────────────────────────────────────
        response = self._build_response(
            job_id=job_id,
            translated_text=result.translated_text,
            source_lang=source_lang,
            target_lang=target_lang,
            model_used=result.model_used,
            latency_ms=result.latency_ms,
            cached=False,
        )
        if persist_warning:
            response["warning"] = persist_warning

        return response

    # ── Batch translation ─────────────────────────────────────────────────────

    async def translate_batch(
        self,
        items: list[dict],         # [{"id": str, "source_text": str}]
        source_lang: str,
        target_lang: str,
        ephemeral: bool = False,
        client_id: str | None = None,
    ) -> dict:
        """
        Translate a list of text items concurrently.

        Returns a dict matching BatchTranslateResponse schema.
        Per-item failures are recorded but do NOT abort the batch.
        """
        # ── Validate batch limits ─────────────────────────────────────────────
        if not items:
            raise BatchLimitExceededError("Batch must contain at least one item")
        if len(items) > self._settings.max_batch_items:
            raise BatchLimitExceededError(
                f"Batch exceeds {self._settings.max_batch_items} item limit",
                detail={"item_count": len(items)},
            )

        total_chars = sum(len(item.get("source_text", "")) for item in items)
        if total_chars > self._settings.max_batch_total_chars:
            raise BatchLimitExceededError(
                f"Batch total characters ({total_chars}) exceeds "
                f"{self._settings.max_batch_total_chars} char limit",
                detail={"total_chars": total_chars},
            )

        # Check for duplicate item IDs
        ids = [item.get("id") for item in items]
        if len(ids) != len(set(ids)):
            raise BatchLimitExceededError("Batch contains duplicate item IDs")

        # ── Concurrent processing ─────────────────────────────────────────────
        semaphore = asyncio.Semaphore(self._settings.batch_concurrency)

        import time as _time
        wall_start = _time.perf_counter()

        async def process_item(item: dict) -> dict:
            item_id = item.get("id", "unknown")
            source_text = item.get("source_text", "")
            async with semaphore:
                try:
                    result = await self.translate(
                        source_text=source_text,
                        source_lang=source_lang,
                        target_lang=target_lang,
                        ephemeral=ephemeral,
                        client_id=client_id,
                    )
                    return {
                        "id": item_id,
                        "status": "success",
                        "translated_text": result["translated_text"],
                        "error": None,
                        "latency_ms": result.get("latency_ms", 0),
                        "cached": result.get("cached", False),
                    }
                except AyaTranslationError as exc:
                    logger.warning(
                        "batch_item_failed",
                        item_id=item_id,
                        error_code=exc.error_code,
                        error=exc.message,
                    )
                    return {
                        "id": item_id,
                        "status": "failed",
                        "translated_text": None,
                        "error": exc.message,
                        "latency_ms": 0,
                        "cached": False,
                    }

        results = await asyncio.gather(*[process_item(item) for item in items])
        wall_latency_ms = int((_time.perf_counter() - wall_start) * 1000)

        succeeded = sum(1 for r in results if r["status"] == "success")
        failed = len(results) - succeeded

        return {
            "results": list(results),
            "total": len(results),
            "succeeded": succeeded,
            "failed": failed,
            "latency_ms": wall_latency_ms,
        }

    # ── Transcription ─────────────────────────────────────────────────────────

    async def transcribe(self, file_content: bytes, language: str) -> str:
        """
        Transcribe an audio file using Cohere Transcribe.
        Delegates to the CohereClient.
        """
        return await self._cohere.transcribe(file_content, language)

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _build_response(
        job_id: str | None,
        translated_text: str,
        source_lang: str,
        target_lang: str,
        model_used: str,
        latency_ms: int,
        cached: bool,
    ) -> dict:
        return {
            "job_id": job_id,
            "translated_text": translated_text,
            "source_lang": source_lang,
            "target_lang": target_lang,
            "model_used": model_used,
            "latency_ms": latency_ms,
            "cached": cached,
        }
