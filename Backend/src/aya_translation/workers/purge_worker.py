"""
workers/purge_worker.py
~~~~~~~~~~~~~~~~~~~~~~~~
Background job: hard-delete TranslationJob rows older than retention window.

Scheduled by APScheduler in main.py to run every 24 hours.
Uses its own DB session — completely independent of request sessions.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import structlog

logger = structlog.get_logger(__name__)


async def purge_old_jobs(session_factory, retention_days: int) -> None:
    """
    Delete all translation_jobs rows older than `retention_days` days.

    This is a HARD DELETE — no soft-delete, no archiving in v1.
    Runs in its own async session to avoid interfering with request sessions.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)

    logger.info(
        "purge_job_starting",
        retention_days=retention_days,
        cutoff=cutoff.isoformat(),
    )

    try:
        from aya_translation.db.repository import TranslationJobRepository

        async with session_factory() as session:
            repo = TranslationJobRepository(session=session)
            deleted_count = await repo.delete_older_than(cutoff=cutoff)
            await session.commit()

        logger.info(
            "purge_job_completed",
            deleted_count=deleted_count,
            cutoff=cutoff.isoformat(),
        )
    except Exception as exc:
        logger.error(
            "purge_job_failed",
            error=str(exc),
            cutoff=cutoff.isoformat(),
        )
        # Do not re-raise — scheduler should retry on next interval
