"""
db/models.py
~~~~~~~~~~~~
SQLAlchemy ORM table definitions.

Rules:
  - Only one table in v1: translation_jobs.
  - All business logic lives in services, NOT here.
  - Alembic migrations are generated from these models.
  - Never store full source/translated text — snippets only (≤200 chars).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Index, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Shared declarative base for all ORM models."""
    pass


def _utcnow() -> datetime:
    """Return current UTC time as a timezone-aware datetime."""
    return datetime.now(timezone.utc)


class TranslationJob(Base):
    """
    Persistent record of a translation request.

    PII policy:
      - source_snippet and translated_snippet are HARD-CAPPED at 200 chars.
      - Full source/translated text is NEVER stored.
      - ephemeral requests are NEVER inserted into this table.

    Multi-tenancy hook:
      - client_id is nullable in v1 (not authenticated).
      - A future Tenant table will reference this column.
    """

    __tablename__ = "translation_jobs"

    # ── Primary key ───────────────────────────────────────────────────────────
    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
        comment="UUID4, client-facing job identifier",
    )

    # ── Timestamps ────────────────────────────────────────────────────────────
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        comment="UTC timestamp of job creation",
    )

    # ── Translation metadata ──────────────────────────────────────────────────
    source_lang: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        comment="BCP-47 language code, e.g. 'hi', 'en'",
    )
    target_lang: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
    )
    model_key: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Cohere model name used for this job",
    )

    # ── Text snippets (PII-safe) ──────────────────────────────────────────────
    source_snippet: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
        comment="First ≤200 chars of source text. NEVER the full text.",
    )
    translated_snippet: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
        comment="First ≤200 chars of translated text. NEVER the full text.",
    )

    # ── Metrics ───────────────────────────────────────────────────────────────
    char_count: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Character count of the source text",
    )
    latency_ms: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="End-to-end latency in milliseconds (Cohere RTT only, excluding cache)",
    )
    cached: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        comment="True if this result was served from cache",
    )

    # ── Status ────────────────────────────────────────────────────────────────
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="'success' | 'failed' | 'partial'",
    )
    quality_notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Reserved for future human-in-the-loop review flags",
    )

    # ── Multi-tenancy hook ────────────────────────────────────────────────────
    client_id: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        index=True,
        comment="X-Client-Id header value; nullable in v1 (not authenticated)",
    )

    # ── Indexes ───────────────────────────────────────────────────────────────
    __table_args__ = (
        # Primary access pattern: recent history, descending
        Index("ix_translation_jobs_created_at", "created_at"),
        # Filter by language pair
        Index("ix_translation_jobs_lang_pair", "source_lang", "target_lang"),
        # Purge worker: find rows older than retention window
        Index("ix_translation_jobs_created_at_status", "created_at", "status"),
    )

    def __repr__(self) -> str:
        return (
            f"<TranslationJob id={self.id!r} "
            f"{self.source_lang}→{self.target_lang} "
            f"status={self.status!r}>"
        )
