"""
api/v1/history.py
~~~~~~~~~~~~~~~~~
Route: GET /history
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

import structlog
from fastapi import APIRouter, Depends, Query

from aya_translation.api.v1.schemas.history import HistoryResponse
from aya_translation.core.dependencies import get_history_service
from aya_translation.services.history_service import HistoryService

logger = structlog.get_logger(__name__)

router = APIRouter(tags=["History"])


@router.get(
    "/history",
    response_model=HistoryResponse,
    summary="Get translation history",
    description=(
        "Retrieve paginated translation job history with optional filters. "
        "Returns metadata and text snippets only — never full source or translated text."
    ),
)
async def get_history(
    source_lang: str | None = Query(default=None, description="Filter by source language code"),
    target_lang: str | None = Query(default=None, description="Filter by target language code"),
    status: Literal["success", "failed", "partial"] | None = Query(
        default=None, description="Filter by job status"
    ),
    date_from: datetime | None = Query(
        default=None, description="Filter jobs created on or after this datetime (ISO 8601)"
    ),
    date_to: datetime | None = Query(
        default=None, description="Filter jobs created on or before this datetime (ISO 8601)"
    ),
    page: int = Query(default=1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Records per page (max 100)"),
    service: HistoryService = Depends(get_history_service),
) -> HistoryResponse:
    if date_from and date_to and date_from > date_to:
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail="date_from must be before date_to")

    result = await service.get_history(
        source_lang=source_lang.lower() if source_lang else None,
        target_lang=target_lang.lower() if target_lang else None,
        status=status,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )
    return HistoryResponse(**result)
