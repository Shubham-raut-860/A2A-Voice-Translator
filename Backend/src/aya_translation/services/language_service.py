"""
services/language_service.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Loads and validates config/supported_languages.yaml.

The loaded config is the single source of truth for:
  - Which language pairs are supported
  - Which model to use for each pair
  - Display names and direction priority

Loaded once at startup; stored as a singleton on app.state.
Hot-reload is out of scope for v1 — a process restart is required.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import structlog
import yaml

from aya_translation.core.exceptions import (
    LanguageConfigError,
    LanguagePairNotSupportedError,
    ModelNotAllowedError,
)

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class LanguagePair:
    """Represents a single supported translation direction."""
    source_lang: str
    target_lang: str
    model_key: str
    display_name: str
    direction: str  # "primary" | "secondary"


class LanguageService:
    """
    In-memory registry of supported language pairs.

    All validation of language pair arguments in API requests
    goes through this service — never hard-coded in routes.
    """

    def __init__(self, config_path: Path) -> None:
        self._pairs: dict[tuple[str, str], LanguagePair] = {}
        self._allowed_models: set[str] = set()
        self._load(config_path)

    # ── Public API ────────────────────────────────────────────────────────────

    def is_supported(self, source_lang: str, target_lang: str) -> bool:
        """Return True if the language pair is in the config."""
        return (source_lang, target_lang) in self._pairs

    def get_pair(self, source_lang: str, target_lang: str) -> LanguagePair:
        """
        Return the LanguagePair config for a given direction.

        Raises LanguagePairNotSupportedError if not found.
        """
        pair = self._pairs.get((source_lang, target_lang))
        if pair is None:
            raise LanguagePairNotSupportedError(
                f"Language pair {source_lang!r} → {target_lang!r} is not supported. "
                f"Call GET /api/v1/languages for the full list.",
                detail={"source_lang": source_lang, "target_lang": target_lang},
            )
        return pair

    def get_model_for_pair(self, source_lang: str, target_lang: str) -> str:
        """Return the configured model key for a language pair."""
        return self.get_pair(source_lang, target_lang).model_key

    def validate_model_key(self, model_key: str) -> None:
        """
        Raise ModelNotAllowedError if model_key is not in the allowlist.

        Callers should only invoke this when the client explicitly overrides
        the model — for config-resolved models, validation is implicit.
        """
        if model_key not in self._allowed_models:
            raise ModelNotAllowedError(
                f"Model {model_key!r} is not in the allowed model list.",
                detail={"allowed": sorted(self._allowed_models)},
            )

    def get_all_pairs(self) -> list[LanguagePair]:
        """Return all configured language pairs, ordered by direction then name."""
        return sorted(
            self._pairs.values(),
            key=lambda p: (p.direction != "primary", p.display_name),
        )

    @property
    def allowed_models(self) -> frozenset[str]:
        return frozenset(self._allowed_models)

    # ── Private loader ────────────────────────────────────────────────────────

    def _load(self, config_path: Path) -> None:
        """Parse supported_languages.yaml and populate internal registries."""
        if not config_path.exists():
            raise LanguageConfigError(
                f"Language config file not found: {config_path}",
                detail={"path": str(config_path)},
            )

        try:
            raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            raise LanguageConfigError(
                "Failed to parse supported_languages.yaml",
                detail=str(exc),
            ) from exc

        if not isinstance(raw, dict):
            raise LanguageConfigError("supported_languages.yaml must be a YAML mapping at root")

        # Load allowed models
        allowed = raw.get("allowed_models", [])
        if not allowed:
            raise LanguageConfigError("supported_languages.yaml must define `allowed_models`")
        self._allowed_models = set(allowed)

        # Load language pairs
        pairs_raw = raw.get("pairs", [])
        if not pairs_raw:
            raise LanguageConfigError("supported_languages.yaml must define at least one `pairs` entry")

        for entry in pairs_raw:
            src = entry.get("source_lang", "").strip().lower()
            tgt = entry.get("target_lang", "").strip().lower()
            model = entry.get("model_key", "").strip()
            display = entry.get("display_name", f"{src} → {tgt}")
            direction = entry.get("direction", "secondary")

            if not src or not tgt:
                raise LanguageConfigError(
                    "Each pair entry must have source_lang and target_lang",
                    detail=entry,
                )
            if model not in self._allowed_models:
                raise LanguageConfigError(
                    f"Pair {src}→{tgt} uses model {model!r} which is not in allowed_models",
                    detail=entry,
                )

            self._pairs[(src, tgt)] = LanguagePair(
                source_lang=src,
                target_lang=tgt,
                model_key=model,
                display_name=display,
                direction=direction,
            )

        logger.info(
            "language_config_loaded",
            pair_count=len(self._pairs),
            allowed_models=sorted(self._allowed_models),
            config_path=str(config_path),
        )
