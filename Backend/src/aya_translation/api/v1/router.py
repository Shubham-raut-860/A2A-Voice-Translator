"""
api/v1/router.py
~~~~~~~~~~~~~~~~
Aggregates all v1 route modules into a single APIRouter.
Included in main.py with the /api/v1 prefix.
"""

from __future__ import annotations

from fastapi import APIRouter

from aya_translation.api.v1 import history, languages, translate, transcribe

router = APIRouter()

router.include_router(translate.router)
router.include_router(history.router)
router.include_router(languages.router)
router.include_router(transcribe.router)
