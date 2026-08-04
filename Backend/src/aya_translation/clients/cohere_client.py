"""
clients/cohere_client.py
~~~~~~~~~~~~~~~~~~~~~~~~
The ONLY file in this codebase that imports `cohere`.

Wraps Cohere SDK ClientV2 with:
  - Structured prompt engineering (system + user turns via Chat API)
  - Retry logic (network errors and 5xx only)
  - Timeout enforcement
  - Error mapping to domain exceptions (never leaks SDK types to callers)
  - Safe logging (no text content in log lines)

TranslationResult is the only type that crosses the boundary out of this module.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass

import structlog

from aya_translation.core.exceptions import (
    TranslationConfigError,
    TranslationRateLimitError,
    TranslationTimeoutError,
    TranslationUpstreamError,
)
from aya_translation.core.logging import safe_snippet

logger = structlog.get_logger(__name__)

# Language code → full language name (used in system prompt for clarity)
_LANG_NAMES: dict[str, str] = {
    # Indian languages
    "en": "English",
    "hi": "Hindi",
    "mr": "Marathi",
    "te": "Telugu",
    "ta": "Tamil",
    "bn": "Bengali",
    "gu": "Gujarati",
    "kn": "Kannada",
    "ml": "Malayalam",
    "pa": "Punjabi",
    "ur": "Urdu",
    "or": "Odia",
    "as": "Assamese",
    "ne": "Nepali",
    "sa": "Sanskrit",
    # European languages
    "fr": "French",
    "es": "Spanish",
    "de": "German",
    "it": "Italian",
    "pt": "Portuguese",
    "ru": "Russian",
    "nl": "Dutch",
    "pl": "Polish",
    "uk": "Ukrainian",
    "sv": "Swedish",
    "el": "Greek",
    "ro": "Romanian",
    "cs": "Czech",
    "hu": "Hungarian",
    "he": "Hebrew",
    # Asian languages
    "zh": "Chinese (Simplified)",
    "ja": "Japanese",
    "ko": "Korean",
    "ar": "Arabic",
    "fa": "Persian",
    "tr": "Turkish",
    "id": "Indonesian",
    "vi": "Vietnamese",
    "th": "Thai",
    # African languages
    "sw": "Swahili",
}


@dataclass
class TranslationResult:
    """The clean output of a single Cohere translation call."""
    translated_text: str
    model_used: str
    latency_ms: int


class CohereClient:
    """
    Async wrapper around Cohere SDK ClientV2.

    Lifecycle: instantiated once at startup, shared across all requests.
    The underlying Cohere client is thread-safe for concurrent async use.
    """

    def __init__(
        self,
        api_key: str,
        default_model: str = "aya-23-35b",
        timeout_s: float = 8.0,
        max_retries: int = 2,
    ) -> None:
        # Import here — only this module ever imports cohere
        import cohere  # noqa: PLC0415

        self._client = cohere.ClientV2(
            api_key=api_key,
            timeout=timeout_s,
        )
        self._api_key = api_key
        self._default_model = default_model
        self._timeout_s = timeout_s
        self._max_retries = max_retries

        logger.info(
            "cohere_client_initialized",
            default_model=default_model,
            timeout_s=timeout_s,
            max_retries=max_retries,
        )

    async def translate(
        self,
        source_text: str,
        source_lang: str,
        target_lang: str,
        model_key: str | None = None,
    ) -> TranslationResult:
        """
        Translate source_text from source_lang to target_lang using Aya.

        Uses the Chat API with a strict system prompt to enforce translation-only
        output (no explanations, no preamble). See _build_messages() for details.

        Raises:
            TranslationTimeoutError: Cohere call exceeded timeout.
            TranslationRateLimitError: Cohere returned HTTP 429.
            TranslationUpstreamError: Cohere returned 5xx or network error.
            TranslationConfigError: API key or model is invalid (401 / 404).
        """
        model = model_key or self._default_model
        messages = self._build_messages(source_text, source_lang, target_lang)

        attempt = 0
        last_error: Exception | None = None

        while attempt <= self._max_retries:
            try:
                start = time.perf_counter()
                response = await asyncio.wait_for(
                    self._call_cohere(model=model, messages=messages),
                    timeout=self._timeout_s,
                )
                latency_ms = int((time.perf_counter() - start) * 1000)

                translated_text = self._extract_text(response)
                cleaned_text = _post_process(translated_text)

                logger.info(
                    "cohere_translation_success",
                    model=model,
                    source_lang=source_lang,
                    target_lang=target_lang,
                    latency_ms=latency_ms,
                    attempt=attempt + 1,
                    output_snippet=safe_snippet(cleaned_text, 80),
                )

                return TranslationResult(
                    translated_text=cleaned_text,
                    model_used=model,
                    latency_ms=latency_ms,
                )

            except asyncio.TimeoutError:
                logger.warning(
                    "cohere_timeout",
                    model=model,
                    attempt=attempt + 1,
                    timeout_s=self._timeout_s,
                )
                raise TranslationTimeoutError(
                    f"Cohere API did not respond within {self._timeout_s}s"
                )

            except Exception as exc:
                mapped = self._map_exception(exc)
                if mapped is not None:
                    raise mapped from exc

                # Retryable error (network / 5xx)
                last_error = exc
                attempt += 1
                if attempt <= self._max_retries:
                    backoff = 2 ** (attempt - 1)   # 1s, 2s
                    logger.warning(
                        "cohere_retrying",
                        model=model,
                        attempt=attempt,
                        backoff_s=backoff,
                        error=str(exc),
                    )
                    await asyncio.sleep(backoff)

        raise TranslationUpstreamError(
            f"Cohere API failed after {self._max_retries + 1} attempts",
            detail=str(last_error),
        )

    async def transcribe(self, file_content: bytes, language: str) -> str:
        """
        Transcribe audio using the Cohere Transcribe model.
        Returns the recognized text.
        """
        import io
        file_obj = io.BytesIO(file_content)
        # Cohere API only accepts specific extensions (flac, mp3, mpeg, mpga, ogg, wav, m4a, aac).
        # By providing a .wav extension, Cohere's internal ffmpeg can properly probe the webm/opus stream.
        file_obj.name = "audio.wav" 

        attempt = 0
        last_error: Exception | None = None

        while attempt <= self._max_retries:
            try:
                loop = asyncio.get_event_loop()
                response = await asyncio.wait_for(
                    loop.run_in_executor(
                        None,
                        lambda: self._client.audio.transcriptions.create(
                            model="cohere-transcribe-03-2026",
                            language=language,
                            file=file_obj,
                        ),
                    ),
                    timeout=self._timeout_s * 2,  # Give audio more time
                )
                return response.text

            except asyncio.TimeoutError:
                raise TranslationTimeoutError(f"Cohere Transcribe did not respond within {self._timeout_s * 2}s")
            except Exception as exc:
                mapped = self._map_exception(exc)
                if mapped is not None:
                    raise mapped from exc
                
                last_error = exc
                attempt += 1
                if attempt <= self._max_retries:
                    await asyncio.sleep(2 ** (attempt - 1))
                    # Reset the file pointer for retry
                    file_obj.seek(0)
        
        raise TranslationUpstreamError(
            f"Cohere Transcribe failed after {self._max_retries + 1} attempts",
            detail=str(last_error)
        )

    # ── Prompt engineering ────────────────────────────────────────────────────

    def _build_messages(
        self,
        source_text: str,
        source_lang: str,
        target_lang: str,
    ) -> list[dict[str, str]]:
        """
        Construct the system + user message pair for the Aya Chat API.

        System prompt is strict and explicit to prevent Aya from adding
        commentary, explanations, or alternative translations.
        """
        tgt_name = _LANG_NAMES.get(target_lang, target_lang.upper())

        if source_lang.lower() == "auto":
            src_instruction = "Identify the language of the user's text and translate it"
        else:
            src_name = _LANG_NAMES.get(source_lang, source_lang.upper())
            src_instruction = f"Translate the user's text from {src_name}"

        system_prompt = (
            f"You are a professional, highly fluent translation engine.\n"
            f"{src_instruction} to {tgt_name}.\n"
            f"Rules:\n"
            f"- Provide a natural, conversational, and contextually accurate translation rather than a rigid word-for-word literal translation.\n"
            f"- Output ONLY the final translated text. No explanations, notes, or alternatives.\n"
            f"- Preserve original formatting: line breaks, punctuation, numbers.\n"
            f"- Keep untranslatable proper nouns (names, brands, acronyms) as-is.\n"
            f"- Do NOT add any prefix such as 'Translation:' or 'Here is the translation:'.\n"
            f"- Do NOT add any suffix, footnote, or commentary.\n"
            f"- If the text is already in {tgt_name}, return it unchanged."
        )

        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": source_text},
        ]

    # ── Cohere I/O ────────────────────────────────────────────────────────────

    async def _call_cohere(self, model: str, messages: list[dict[str, str]]):  # type: ignore[return]
        """
        Await the Cohere chat completion.

        The Cohere SDK's ClientV2.chat() may be synchronous internally.
        We run it in the default executor to avoid blocking the event loop.
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            lambda: self._client.chat(model=model, messages=messages),
        )

    def _extract_text(self, response) -> str:  # type: ignore[return]
        """Pull the assistant message text from a Cohere chat response."""
        try:
            return response.message.content[0].text
        except (AttributeError, IndexError, TypeError) as exc:
            raise TranslationUpstreamError(
                "Unexpected response structure from Cohere API",
                detail=str(exc),
            ) from exc

    # ── Error mapping ─────────────────────────────────────────────────────────

    def _map_exception(self, exc: Exception):  # type: ignore[return]
        """
        Map Cohere SDK exceptions to domain exceptions.

        Returns a domain exception if the error is non-retryable (4xx, auth, config).
        Returns None for retryable errors (network, 5xx) — caller handles retry.
        """
        exc_type = type(exc).__name__
        exc_module = type(exc).__module__

        # Only map Cohere SDK exceptions
        if "cohere" not in exc_module:
            return None   # likely a network error — retryable

        if "AuthenticationError" in exc_type or "UnauthorizedError" in exc_type:
            return TranslationConfigError(
                "Cohere authentication failed — check COHERE_API_KEY",
                detail="Auth error (key details redacted)",
            )

        if "TooManyRequestsError" in exc_type or "RateLimitError" in exc_type:
            retry_after = getattr(exc, "retry_after", 5) or 5
            return TranslationRateLimitError(
                "Cohere API rate limit exceeded",
                retry_after=int(retry_after),
            )

        if "NotFoundError" in exc_type:
            return TranslationUpstreamError(
                "Cohere model not found — check model_key in config",
                detail=exc_type,
            )

        # 5xx and unknown Cohere errors — retryable, return None
        return None

    # ── Healthcheck ───────────────────────────────────────────────────────────

    def is_api_key_present(self) -> bool:
        """Lightweight check: does the client have a non-empty API key?"""
        # We can't call Cohere on every /ready check — too slow and costly.
        # The real key validity is proven on the first actual translation call.
        return bool(self._api_key)


def _post_process(text: str) -> str:
    """
    Light post-processing applied to every Cohere output before returning.

    Operations (in order):
      1. Strip leading/trailing whitespace.
      2. Normalize internal whitespace runs to single spaces.
      3. Fix common UTF-8 encoding artifacts (Mojibake).

    This function must remain stateless and side-effect-free.
    """
    if not text:
        return text

    # 1. Strip
    text = text.strip()

    # 2. Normalize whitespace (preserve intentional newlines)
    import re
    text = re.sub(r"[ \t]+", " ", text)          # collapse spaces/tabs
    text = re.sub(r"\n{3,}", "\n\n", text)        # at most 2 consecutive newlines

    # 3. Fix common Mojibake (e.g., â€™ → ')
    try:
        text = text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass  # text is already valid UTF-8 — no fix needed

    return text
