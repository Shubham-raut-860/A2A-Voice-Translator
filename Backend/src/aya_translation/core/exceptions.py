"""
core/exceptions.py
~~~~~~~~~~~~~~~~~~
Domain exception hierarchy.

Rules:
- Every domain error is a subclass of AyaTranslationError.
- Each exception class maps to a specific HTTP status code (http_status).
- API layer catches these and converts them to ErrorEnvelope responses.
- Never let raw Cohere SDK exceptions or SQLAlchemy errors reach the API layer.
"""

from __future__ import annotations

from typing import Any


class AyaTranslationError(Exception):
    """Base exception for all domain errors in this service."""

    http_status: int = 500
    error_code: str = "INTERNAL_ERROR"

    def __init__(self, message: str, detail: Any = None) -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail


# ── Validation errors (4xx) ───────────────────────────────────────────────────

class ValidationError(AyaTranslationError):
    """Input failed domain-level validation (supplement to Pydantic validation)."""
    http_status = 422
    error_code = "VALIDATION_ERROR"


class LanguagePairNotSupportedError(AyaTranslationError):
    """The requested language pair is not in supported_languages.yaml."""
    http_status = 422
    error_code = "LANGUAGE_PAIR_NOT_SUPPORTED"


class ModelNotAllowedError(AyaTranslationError):
    """The requested model_key is not in the allowlist."""
    http_status = 422
    error_code = "MODEL_NOT_ALLOWED"


class TextTooLongError(AyaTranslationError):
    """Source text exceeds the configured character limit."""
    http_status = 422
    error_code = "TEXT_TOO_LONG"


class BatchLimitExceededError(AyaTranslationError):
    """Batch request violates item count or total char limits."""
    http_status = 422
    error_code = "BATCH_LIMIT_EXCEEDED"


# ── Rate limiting (429) ───────────────────────────────────────────────────────

class RateLimitError(AyaTranslationError):
    """Client has exceeded the request rate limit."""
    http_status = 429
    error_code = "RATE_LIMIT_EXCEEDED"


class TranslationRateLimitError(AyaTranslationError):
    """Cohere API returned a 429 rate limit response."""
    http_status = 429
    error_code = "UPSTREAM_RATE_LIMIT"

    def __init__(self, message: str, retry_after: int = 5, detail: Any = None) -> None:
        super().__init__(message, detail)
        self.retry_after = retry_after


# ── Upstream / dependency errors (503) ───────────────────────────────────────

class TranslationUpstreamError(AyaTranslationError):
    """Cohere API returned a 5xx or unexpected error."""
    http_status = 503
    error_code = "UPSTREAM_ERROR"


class TranslationTimeoutError(AyaTranslationError):
    """Cohere API call timed out."""
    http_status = 503
    error_code = "UPSTREAM_TIMEOUT"


class DatabaseUnavailableError(AyaTranslationError):
    """Database is unreachable (used for graceful degradation, not surfaced to clients)."""
    http_status = 503
    error_code = "DATABASE_UNAVAILABLE"


# ── Configuration errors (500) ────────────────────────────────────────────────

class TranslationConfigError(AyaTranslationError):
    """
    Service misconfiguration (e.g., invalid API key format).
    Must NOT expose key material in message or detail.
    """
    http_status = 500
    error_code = "CONFIG_ERROR"


class LanguageConfigError(AyaTranslationError):
    """supported_languages.yaml is missing or malformed."""
    http_status = 500
    error_code = "LANGUAGE_CONFIG_ERROR"
