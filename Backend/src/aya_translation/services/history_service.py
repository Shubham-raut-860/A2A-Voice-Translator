"""
services/history_service.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~
Handles all translation history queries.

Thin layer between the API route and TranslationJobRepository.
Owns pagination logic and response assembly.
"""

from __future__ import annotations

from datetime import datetime

import structlog

from aya_translation.core.config import Settings
from aya_translation.db.repository import HistoryFilters, TranslationJobRepository

logger = structlog.get_logger(__name__)


class HistoryService:
    """Paginated, filterable access to translation_jobs history."""

    def __init__(self, settings: Settings, repository: TranslationJobRepository) -> None:
        self._settings = settings
        self._repo = repository

    async def get_history(
        self,
        source_lang: str | None = None,
        target_lang: str | None = None,
        status: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        """
        Return paginated translation job history with optional filters.

        Returns a dict matching HistoryResponse schema.
        """
        filters = HistoryFilters(
            source_lang=source_lang,
            target_lang=target_lang,
            status=status,
            date_from=date_from,
            date_to=date_to,
        )

        total = await self._repo.count(filters)
        items = await self._repo.get_history(filters, page=page, page_size=page_size)

        has_next = (page * page_size) < total

        logger.info(
            "history_query",
            total=total,
            page=page,
            page_size=page_size,
            has_next=has_next,
            filters={
                "source_lang": source_lang,
                "target_lang": target_lang,
                "status": status,
            },
        )

        return {
            "items": [self._serialize_job(job) for job in items],
            "total": total,
            "page": page,
            "page_size": page_size,
            "has_next": has_next,
        }

    @staticmethod
    def _serialize_job(job) -> dict:
        """Convert a TranslationJob ORM object to a response dict."""
        return {
            "id": job.id,
            "created_at": job.created_at.isoformat(),
            "source_lang": job.source_lang,
            "target_lang": job.target_lang,
            "model_key": job.model_key,
            "source_snippet": job.source_snippet,
            "translated_snippet": job.translated_snippet,
            "char_count": job.char_count,
            "latency_ms": job.latency_ms,
            "status": job.status,
            "cached": job.cached,
        }
