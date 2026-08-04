"""
core/config.py
~~~~~~~~~~~~~~
Single source of truth for all application settings.
Loaded once at startup via get_settings() (lru_cache).
All values are driven by environment variables / .env file.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application configuration.

    All fields map 1-to-1 to environment variables (case-insensitive).
    Document every variable in .env.example — that file is the user-facing
    reference, this class is the code-level contract.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",           # silently ignore unknown env vars
    )

    # ── Required ─────────────────────────────────────────────────────────────
    cohere_api_key: str = Field(..., description="Cohere platform API key")

    # ── Cohere client ─────────────────────────────────────────────────────────
    cohere_default_model: str = Field(
        default="aya-23-35b",
        description="Fallback model when not specified in supported_languages.yaml",
    )
    cohere_timeout_s: float = Field(default=8.0, gt=0)
    cohere_max_retries: int = Field(default=2, ge=0, le=5)

    # ── Database ──────────────────────────────────────────────────────────────
    database_url: str = Field(
        default="sqlite+aiosqlite:///./aya_translation.db",
        description=(
            "SQLAlchemy async database URL. "
            "Swap to postgresql+asyncpg://... for production."
        ),
    )
    run_migrations_on_start: bool = Field(
        default=True,
        description="Run Alembic migrations automatically at startup",
    )

    # ── Cache ─────────────────────────────────────────────────────────────────
    cache_backend: Literal["lru", "redis"] = Field(default="lru")
    cache_max_size: int = Field(default=1000, gt=0)
    cache_ttl_seconds: int = Field(default=86_400, gt=0)  # 24 h
    redis_url: str = Field(default="redis://localhost:6379/0")

    # ── Rate limiting ─────────────────────────────────────────────────────────
    rate_limit_rpm: int = Field(default=60, gt=0)

    # ── Translation constraints ───────────────────────────────────────────────
    max_chars_per_request: int = Field(default=2000, gt=0)
    max_batch_items: int = Field(default=50, gt=0)
    max_batch_total_chars: int = Field(default=15_000, gt=0)
    batch_concurrency: int = Field(default=5, ge=1, le=20)

    # ── History & retention ───────────────────────────────────────────────────
    history_retention_days: int = Field(default=30, gt=0)
    snippet_max_length: int = Field(default=200, gt=0)
    log_snippet_max_length: int = Field(default=100, gt=0)

    # ── API ───────────────────────────────────────────────────────────────────
    allowed_origins: str = Field(
        default="http://localhost:3000,http://localhost:5173",
        description="Comma-separated CORS allowed origins",
    )
    api_v1_prefix: str = Field(default="/api/v1")

    # ── Observability ─────────────────────────────────────────────────────────
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO"
    )
    log_format: Literal["json", "console"] = Field(default="console")

    # ── Runtime ───────────────────────────────────────────────────────────────
    environment: Literal["development", "staging", "production"] = Field(
        default="development"
    )
    languages_config_path: str = Field(default="config/supported_languages.yaml")

    # ── Derived properties ────────────────────────────────────────────────────

    @property
    def allowed_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a list."""
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def languages_config_full_path(self) -> Path:
        """Resolve languages config relative to the working directory."""
        return Path(self.languages_config_path)

    @field_validator("cohere_api_key")
    @classmethod
    def api_key_must_not_be_placeholder(cls, v: str) -> str:
        if v in {"your-cohere-api-key-here", "", "REPLACE_ME"}:
            raise ValueError(
                "COHERE_API_KEY is not set. "
                "Copy .env.example to .env and fill in your key."
            )
        return v


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """
    Return the singleton Settings instance.

    Uses lru_cache so the .env file is parsed exactly once per process.
    In tests, call get_settings.cache_clear() before patching env vars.
    """
    return Settings()
