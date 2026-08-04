from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException
import structlog
from aya_translation.core.dependencies import get_translation_service
from aya_translation.services.translation_service import TranslationService
from pydantic import BaseModel

logger = structlog.get_logger(__name__)

router = APIRouter(tags=["Transcription"])

class TranscribeResponse(BaseModel):
    text: str

@router.post(
    "/transcribe",
    response_model=TranscribeResponse,
    summary="Transcribe audio",
    description="Transcribe an audio file using Cohere Transcribe",
)
async def transcribe(
    file: UploadFile = File(...),
    language: str = Form("en"),
    service: TranslationService = Depends(get_translation_service),
) -> TranscribeResponse:
    if not file.content_type.startswith("audio/"):
        raise HTTPException(status_code=400, detail="File must be an audio file")
    
    content = await file.read()
    
    # Delegate to CohereClient via TranslationService
    # But wait, TranslationService doesn't have a transcribe method yet.
    # Let's add it to the service or call the client directly.
    # Since TranslationService orchestrates the clients, let's add `transcribe` to it.
    
    try:
        text = await service.transcribe(content, language)
        return TranscribeResponse(text=text)
    except Exception as exc:
        logger.error("transcription_failed", error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc))
