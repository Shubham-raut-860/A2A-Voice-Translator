"""
api/v1/languages.py
~~~~~~~~~~~~~~~~~~~
Route: GET /languages
"""

from __future__ import annotations

from pydantic import BaseModel
from fastapi import APIRouter, Depends, Request

from aya_translation.core.dependencies import get_language_service
from aya_translation.services.language_service import LanguageService

router = APIRouter(tags=["Languages"])


class LanguagePairResponse(BaseModel):
    source_lang: str
    target_lang: str
    model_key: str
    display_name: str
    direction: str


class LanguagesResponse(BaseModel):
    pairs: list[LanguagePairResponse]
    total: int


@router.get(
    "/languages",
    response_model=LanguagesResponse,
    summary="List supported language pairs",
    description=(
        "Returns all supported translation directions and their configured Aya model. "
        "This data is loaded from config/supported_languages.yaml at startup. "
        "No DB or Cohere call is made — response is instant."
    ),
)
async def get_languages(
    language_service: LanguageService = Depends(get_language_service),
) -> LanguagesResponse:
    pairs = language_service.get_all_pairs()
    return LanguagesResponse(
        pairs=[
            LanguagePairResponse(
                source_lang=p.source_lang,
                target_lang=p.target_lang,
                model_key=p.model_key,
                display_name=p.display_name,
                direction=p.direction,
            )
            for p in pairs
        ],
        total=len(pairs),
    )
