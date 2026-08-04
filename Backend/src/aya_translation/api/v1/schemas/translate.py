"""
api/v1/schemas/translate.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~
Pydantic v2 request/response schemas for translation endpoints.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class TranslateRequest(BaseModel):
    """Request body for POST /api/v1/translate."""

    source_text: str = Field(
        ...,
        min_length=1,
        description="Text to translate. Max 2000 characters.",
        examples=["नमस्ते, आप कैसे हैं?"],
    )
    source_lang: str = Field(
        ...,
        min_length=2,
        max_length=10,
        description="BCP-47 source language code (e.g. 'hi', 'en')",
        examples=["hi"],
    )
    target_lang: str = Field(
        ...,
        min_length=2,
        max_length=10,
        description="BCP-47 target language code",
        examples=["en"],
    )
    model_key: str | None = Field(
        default=None,
        description=(
            "Optional model override. Must be in the allowed models list. "
            "Defaults to the config-defined model for this language pair."
        ),
        examples=["aya-23-35b"],
    )
    ephemeral: bool = Field(
        default=False,
        description=(
            "When true, translation is performed in-memory only. "
            "No DB write, no cache read/write. job_id will be null."
        ),
    )

    @field_validator("source_lang", "target_lang", mode="before")
    @classmethod
    def normalize_lang_code(cls, v: str) -> str:
        return v.strip().lower()

    @model_validator(mode="after")
    def langs_must_differ(self) -> "TranslateRequest":
        if self.source_lang == self.target_lang:
            raise ValueError("source_lang and target_lang must be different")
        return self


class TranslateResponse(BaseModel):
    """Response body for POST /api/v1/translate."""

    job_id: str | None = Field(
        description="UUID of the persisted TranslationJob. Null for ephemeral requests or DB failures."
    )
    translated_text: str
    source_lang: str
    target_lang: str
    model_used: str
    latency_ms: int = Field(description="Cohere API RTT in milliseconds (0 for cache hits)")
    cached: bool = Field(description="True if this result was served from cache")
    warning: str | None = Field(
        default=None,
        description="Non-fatal warning, e.g. if history write failed but translation succeeded",
    )


# ── Batch ─────────────────────────────────────────────────────────────────────

class BatchItem(BaseModel):
    """A single item within a batch translation request."""

    id: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="Caller-supplied correlation ID for this item (e.g. 'row-42')",
        examples=["row-1"],
    )
    source_text: str = Field(
        ...,
        min_length=1,
        description="Text to translate. Max 2000 characters per item.",
        examples=["राष्ट्रीय रक्षा अनुसंधान"],
    )


class BatchTranslateRequest(BaseModel):
    """Request body for POST /api/v1/translate/batch."""

    items: list[BatchItem] = Field(
        ...,
        min_length=1,
        max_length=50,
        description="List of items to translate (1–50 items)",
    )
    source_lang: str = Field(
        ...,
        min_length=2,
        max_length=10,
        description="BCP-47 source language code applied to ALL items",
        examples=["hi"],
    )
    target_lang: str = Field(
        ...,
        min_length=2,
        max_length=10,
        description="BCP-47 target language code applied to ALL items",
        examples=["en"],
    )
    ephemeral: bool = Field(
        default=False,
        description="When true, applies ephemeral mode to ALL items in the batch",
    )

    @field_validator("source_lang", "target_lang", mode="before")
    @classmethod
    def normalize_lang_code(cls, v: str) -> str:
        return v.strip().lower()

    @model_validator(mode="after")
    def langs_must_differ(self) -> "BatchTranslateRequest":
        if self.source_lang == self.target_lang:
            raise ValueError("source_lang and target_lang must be different")
        return self


class BatchItemResult(BaseModel):
    """Result for a single item in a batch response."""

    id: str
    status: Literal["success", "failed"]
    translated_text: str | None = None
    error: str | None = None
    latency_ms: int
    cached: bool


class BatchTranslateResponse(BaseModel):
    """Response body for POST /api/v1/translate/batch."""

    results: list[BatchItemResult]
    total: int
    succeeded: int
    failed: int
    latency_ms: int = Field(description="Wall-clock time for the entire batch in milliseconds")
