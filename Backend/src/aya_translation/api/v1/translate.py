"""
api/v1/translate.py
~~~~~~~~~~~~~~~~~~~
Routes: POST /translate  and  POST /translate/batch

These routes are thin — no business logic here.
All orchestration is delegated to TranslationService.
"""

from __future__ import annotations

import structlog
from fastapi import APIRouter, Depends, Header, Request

from aya_translation.api.v1.schemas.translate import (
    BatchTranslateRequest,
    BatchTranslateResponse,
    TranslateRequest,
    TranslateResponse,
)
from aya_translation.core.dependencies import get_translation_service
from aya_translation.services.translation_service import TranslationService

logger = structlog.get_logger(__name__)

router = APIRouter(tags=["Translation"])


@router.post(
    "/translate",
    response_model=TranslateResponse,
    summary="Translate a single text",
    description=(
        "Translate a single text string between supported language pairs using Cohere Aya. "
        "Set `ephemeral=true` for privacy-sensitive text — no DB write, no cache."
    ),
    response_description="Translation result with metadata",
)
async def translate(
    request: Request,
    body: TranslateRequest,
    x_client_id: str | None = Header(default=None, alias="X-Client-Id"),
    service: TranslationService = Depends(get_translation_service),
) -> TranslateResponse:
    result = await service.translate(
        source_text=body.source_text,
        source_lang=body.source_lang,
        target_lang=body.target_lang,
        model_key=body.model_key,
        ephemeral=body.ephemeral,
        client_id=x_client_id,
    )
    return TranslateResponse(**result)


@router.post(
    "/translate/batch",
    response_model=BatchTranslateResponse,
    summary="Translate a batch of texts",
    description=(
        "Translate up to 50 texts in a single request. "
        "Items are processed concurrently (controlled by BATCH_CONCURRENCY env var). "
        "Individual item failures do NOT abort the batch — check per-item status in the response."
    ),
    response_description="Ordered batch results with per-item status",
)
async def translate_batch(
    request: Request,
    body: BatchTranslateRequest,
    x_client_id: str | None = Header(default=None, alias="X-Client-Id"),
    service: TranslationService = Depends(get_translation_service),
) -> BatchTranslateResponse:
    items_raw = [{"id": item.id, "source_text": item.source_text} for item in body.items]

    result = await service.translate_batch(
        items=items_raw,
        source_lang=body.source_lang,
        target_lang=body.target_lang,
        ephemeral=body.ephemeral,
        client_id=x_client_id,
    )
    return BatchTranslateResponse(**result)
