"""
api/v1/schemas/common.py
~~~~~~~~~~~~~~~~~~~~~~~~
Shared Pydantic v2 types used across multiple schemas.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ErrorEnvelope(BaseModel):
    """Uniform error response for all 4xx/5xx responses."""
    request_id: str | None = Field(None, description="Correlates to X-Request-Id header")
    code: str = Field(..., description="Machine-readable error code, e.g. VALIDATION_ERROR")
    message: str = Field(..., description="Human-readable error description")
    detail: Any = Field(None, description="Optional structured detail (for debugging)")
