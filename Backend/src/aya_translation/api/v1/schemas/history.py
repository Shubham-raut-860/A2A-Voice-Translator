"""
api/v1/schemas/history.py
~~~~~~~~~~~~~~~~~~~~~~~~~
Pydantic v2 schemas for the history endpoint.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class TranslationJobSummary(BaseModel):
    """A single record in the history response. Snippets only — never full text."""

    id: str
    created_at: datetime
    source_lang: str
    target_lang: str
    model_key: str
    source_snippet: str | None = Field(
        description="First ≤200 chars of source text"
    )
    translated_snippet: str | None = Field(
        description="First ≤200 chars of translated text"
    )
    char_count: int | None
    latency_ms: int | None
    status: Literal["success", "failed", "partial"]
    cached: bool


class HistoryResponse(BaseModel):
    """Response body for GET /api/v1/history."""

    items: list[TranslationJobSummary]
    total: int = Field(description="Total number of matching records (for pagination)")
    page: int
    page_size: int
    has_next: bool
