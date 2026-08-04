"""
core/logging.py
~~~~~~~~~~~~~~~
Structured logging setup using structlog.

- JSON renderer in production, colored console renderer in development.
- request_id is bound via contextvars — set once in middleware,
  automatically included in every subsequent log call within the request.
- Provides a strict truncation utility so source/translated text
  NEVER appears in logs beyond the configured limit.
"""

from __future__ import annotations

import logging
import sys
from contextvars import ContextVar
from typing import Any
from uuid import uuid4

import structlog

# ── Context variable ──────────────────────────────────────────────────────────
# Set by RequestIdMiddleware; read automatically by structlog via add_request_id.
_request_id_ctx: ContextVar[str] = ContextVar("request_id", default="")


def get_request_id() -> str:
    return _request_id_ctx.get()


def set_request_id(request_id: str | None = None) -> str:
    rid = request_id or str(uuid4())
    _request_id_ctx.set(rid)
    return rid


# ── Processors ────────────────────────────────────────────────────────────────

def _add_request_id(
    logger: Any, method: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """Inject request_id from context into every log record."""
    rid = get_request_id()
    if rid:
        event_dict["request_id"] = rid
    return event_dict


def _drop_color_message_key(
    logger: Any, method: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """Remove uvicorn's color_message key before JSON serialization."""
    event_dict.pop("color_message", None)
    return event_dict


# ── Setup ─────────────────────────────────────────────────────────────────────

def setup_logging(log_level: str = "INFO", log_format: str = "console") -> None:
    """
    Configure structlog for the entire application.

    Call this exactly ONCE, at application startup (inside create_app / lifespan).
    After this call, use:
        logger = structlog.get_logger(__name__)
        logger.info("event", key=value, ...)
    """
    shared_processors: list[Any] = [
        structlog.contextvars.merge_contextvars,
        _add_request_id,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        _drop_color_message_key,
        structlog.processors.StackInfoRenderer(),
    ]

    if log_format == "json":
        # Production: machine-readable JSON
        renderer: Any = structlog.processors.JSONRenderer()
    else:
        # Development: human-readable, colorized console output
        renderer = structlog.dev.ConsoleRenderer(colors=True)

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared_processors,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            renderer,
        ],
    )

    # Force UTF-8 on Windows to avoid cp1252 UnicodeEncodeError for non-Latin scripts
    import io
    utf8_stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace", line_buffering=True)
    handler = logging.StreamHandler(utf8_stdout)
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(log_level.upper())

    # Silence noisy third-party loggers
    for noisy in ("uvicorn.access", "httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


# ── Utility ───────────────────────────────────────────────────────────────────

def safe_snippet(text: str | None, max_length: int = 100) -> str | None:
    """
    Truncate text to max_length characters for safe inclusion in logs.

    NEVER pass full source_text or translated_text to a logger directly.
    Always wrap with this function first.

    Example:
        logger.debug("source text", snippet=safe_snippet(source_text, settings.log_snippet_max_length))
    """
    if text is None:
        return None
    text = text.strip()
    if len(text) <= max_length:
        return text
    return text[:max_length] + "…"
