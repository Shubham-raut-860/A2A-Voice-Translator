"""
db/repository.py
~~~~~~~~~~~~~~~~
TranslationJobRepository — the ONLY place that writes raw SQL / ORM calls.

Rules:
  - Services receive a repository instance; they never import SQLAlchemy directly.
  - All methods are async.
  - Pagination uses offset/limit (simple, auditable). Cursor pagination is v2+.
  - delete_older_than is called ONLY by the purge worker, never by API routes.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import structlog
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from aya_translation.db.models import TranslationJob

logger = structlog.get_logger(__name__)


@dataclass
class HistoryFilters:
    """Query filters for get_history() — all optional."""
    source_lang: str | None = None
    target_lang: str | None = None
    status: str | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None


class TranslationJobRepository:
    """All database access for TranslationJob rows."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ── Writes ────────────────────────────────────────────────────────────────

    async def insert(self, job: TranslationJob) -> TranslationJob:
        """
        Persist a new TranslationJob row.

        The caller is responsible for ensuring:
          - source_snippet and translated_snippet are ≤200 chars
          - ephemeral jobs are NEVER passed here
        """
        self._session.add(job)
        logger.debug("translation_job_inserted", job_id=job.id, status=job.status)
        return job

    # ── Reads ─────────────────────────────────────────────────────────────────

    async def get_by_id(self, job_id: str) -> TranslationJob | None:
        """Fetch a single job by UUID. Returns None if not found."""
        result = await self._session.execute(
            select(TranslationJob).where(TranslationJob.id == job_id)
        )
        return result.scalar_one_or_none()

    async def get_history(
        self,
        filters: HistoryFilters,
        page: int = 1,
        page_size: int = 20,
    ) -> list[TranslationJob]:
        """
        Return paginated translation job records, newest first.

        page is 1-indexed. Offset = (page - 1) * page_size.
        """
        query = self._build_filter_query(filters)
        query = (
            query
            .order_by(TranslationJob.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        result = await self._session.execute(query)
        return list(result.scalars().all())

    async def count(self, filters: HistoryFilters) -> int:
        """Return total row count matching the given filters (for pagination UI)."""
        count_query = select(func.count()).select_from(
            self._build_filter_query(filters).subquery()
        )
        result = await self._session.execute(count_query)
        return result.scalar_one()

    # ── Maintenance ───────────────────────────────────────────────────────────

    async def delete_older_than(self, cutoff: datetime) -> int:
        """
        Hard-delete all rows with created_at < cutoff.

        Called ONLY by purge_worker. Returns number of rows deleted.
        This is a destructive operation — no soft-delete / archive in v1.
        """
        result = await self._session.execute(
            delete(TranslationJob)
            .where(TranslationJob.created_at < cutoff)
            .returning(TranslationJob.id)
        )
        deleted_count = len(result.fetchall())
        if deleted_count > 0:
            logger.info(
                "translation_jobs_purged",
                deleted_count=deleted_count,
                cutoff=cutoff.isoformat(),
            )
        return deleted_count

    # ── Private helpers ───────────────────────────────────────────────────────

    def _build_filter_query(self, filters: HistoryFilters) -> Any:
        """Build a SELECT query with the given filters applied."""
        query = select(TranslationJob)

        if filters.source_lang:
            query = query.where(TranslationJob.source_lang == filters.source_lang)
        if filters.target_lang:
            query = query.where(TranslationJob.target_lang == filters.target_lang)
        if filters.status:
            query = query.where(TranslationJob.status == filters.status)
        if filters.date_from:
            query = query.where(TranslationJob.created_at >= filters.date_from)
        if filters.date_to:
            query = query.where(TranslationJob.created_at <= filters.date_to)

        return query
