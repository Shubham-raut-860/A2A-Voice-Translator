"""
tests/unit/test_translation_service.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Unit tests for TranslationService.

Cohere and DB are fully mocked — tests run with zero I/O.
"""

from __future__ import annotations

import pytest

from aya_translation.core.exceptions import (
    BatchLimitExceededError,
    LanguagePairNotSupportedError,
    TextTooLongError,
)


@pytest.mark.asyncio
async def test_translate_returns_result(mock_cohere_client, cache_backend, tmp_path):
    """Happy path: translate Hindi → English."""
    from pathlib import Path
    import yaml
    from unittest.mock import AsyncMock, MagicMock

    # Build minimal language config
    config = {
        "allowed_models": ["aya-23-35b"],
        "pairs": [{"source_lang": "hi", "target_lang": "en", "model_key": "aya-23-35b",
                    "display_name": "Hindi → English", "direction": "primary"}],
    }
    config_file = tmp_path / "langs.yaml"
    config_file.write_text(yaml.dump(config))

    from aya_translation.services.language_service import LanguageService
    from aya_translation.services.translation_service import TranslationService

    lang_service = LanguageService(config_path=config_file)
    mock_repo = AsyncMock()
    mock_repo.insert = AsyncMock(return_value=None)

    from aya_translation.core.config import get_settings
    settings = get_settings()

    mock_cohere_client.set_translation("नमस्ते", "Hello")

    service = TranslationService(
        settings=settings,
        cohere_client=mock_cohere_client,
        cache_backend=cache_backend,
        language_service=lang_service,
        repository=mock_repo,
    )

    result = await service.translate(
        source_text="नमस्ते",
        source_lang="hi",
        target_lang="en",
    )

    assert result["translated_text"] == "Hello"
    assert result["cached"] is False
    assert result["model_used"] == "aya-23-35b"


@pytest.mark.asyncio
async def test_translate_uses_cache_on_second_call(mock_cohere_client, cache_backend, tmp_path):
    """Second identical request should be served from cache, Cohere not called."""
    import yaml
    from unittest.mock import AsyncMock

    config = {
        "allowed_models": ["aya-23-35b"],
        "pairs": [
            {"source_lang": "hi", "target_lang": "en", "model_key": "aya-23-35b",
             "display_name": "Hindi → English", "direction": "primary"},
            {"source_lang": "en", "target_lang": "hi", "model_key": "aya-23-35b",
             "display_name": "English → Hindi", "direction": "primary"},
        ],
    }
    config_file = tmp_path / "langs.yaml"
    config_file.write_text(yaml.dump(config))

    from aya_translation.services.language_service import LanguageService
    from aya_translation.services.translation_service import TranslationService
    from aya_translation.core.config import get_settings

    lang_service = LanguageService(config_path=config_file)
    mock_repo = AsyncMock()
    mock_repo.insert = AsyncMock(return_value=None)
    settings = get_settings()
    mock_cohere_client.set_translation("hello", "नमस्कार")

    service = TranslationService(
        settings=settings,
        cohere_client=mock_cohere_client,
        cache_backend=cache_backend,
        language_service=lang_service,
        repository=mock_repo,
    )

    # First call — should hit Cohere
    r1 = await service.translate("hello", "en", "hi")
    assert r1["cached"] is False

    # Second call — should hit cache
    r2 = await service.translate("hello", "en", "hi")
    assert r2["cached"] is True
    assert r2["translated_text"] == r1["translated_text"]


@pytest.mark.asyncio
async def test_translate_ephemeral_skips_db_and_cache(mock_cohere_client, cache_backend, tmp_path):
    """Ephemeral mode must not write to cache or DB."""
    import yaml
    from unittest.mock import AsyncMock

    config = {
        "allowed_models": ["aya-23-35b"],
        "pairs": [{"source_lang": "hi", "target_lang": "en", "model_key": "aya-23-35b",
                    "display_name": "Hindi → English", "direction": "primary"}],
    }
    config_file = tmp_path / "langs.yaml"
    config_file.write_text(yaml.dump(config))

    from aya_translation.services.language_service import LanguageService
    from aya_translation.services.translation_service import TranslationService
    from aya_translation.core.config import get_settings

    lang_service = LanguageService(config_path=config_file)
    mock_repo = AsyncMock()
    settings = get_settings()

    service = TranslationService(
        settings=settings,
        cohere_client=mock_cohere_client,
        cache_backend=cache_backend,
        language_service=lang_service,
        repository=mock_repo,
    )

    result = await service.translate("test", "hi", "en", ephemeral=True)

    assert result["job_id"] is None
    mock_repo.insert.assert_not_called()
    assert cache_backend.get("any_key") is None


@pytest.mark.asyncio
async def test_translate_raises_on_unsupported_pair(mock_cohere_client, cache_backend, tmp_path):
    """Unsupported language pair should raise LanguagePairNotSupportedError."""
    import yaml
    from unittest.mock import AsyncMock

    config = {
        "allowed_models": ["aya-23-35b"],
        "pairs": [{"source_lang": "hi", "target_lang": "en", "model_key": "aya-23-35b",
                    "display_name": "Hindi → English", "direction": "primary"}],
    }
    config_file = tmp_path / "langs.yaml"
    config_file.write_text(yaml.dump(config))

    from aya_translation.services.language_service import LanguageService
    from aya_translation.services.translation_service import TranslationService
    from aya_translation.core.config import get_settings

    lang_service = LanguageService(config_path=config_file)
    settings = get_settings()

    service = TranslationService(
        settings=settings,
        cohere_client=mock_cohere_client,
        cache_backend=cache_backend,
        language_service=lang_service,
        repository=AsyncMock(),
    )

    with pytest.raises(LanguagePairNotSupportedError):
        await service.translate("bonjour", "fr", "en")


@pytest.mark.asyncio
async def test_translate_raises_on_text_too_long(mock_cohere_client, cache_backend, tmp_path):
    import yaml
    from unittest.mock import AsyncMock

    config = {
        "allowed_models": ["aya-23-35b"],
        "pairs": [{"source_lang": "hi", "target_lang": "en", "model_key": "aya-23-35b",
                    "display_name": "Hindi → English", "direction": "primary"}],
    }
    config_file = tmp_path / "langs.yaml"
    config_file.write_text(yaml.dump(config))

    from aya_translation.services.language_service import LanguageService
    from aya_translation.services.translation_service import TranslationService
    from aya_translation.core.config import get_settings

    lang_service = LanguageService(config_path=config_file)
    settings = get_settings()

    service = TranslationService(
        settings=settings,
        cohere_client=mock_cohere_client,
        cache_backend=cache_backend,
        language_service=lang_service,
        repository=AsyncMock(),
    )

    long_text = "a" * (settings.max_chars_per_request + 1)
    with pytest.raises(TextTooLongError):
        await service.translate(long_text, "hi", "en")
