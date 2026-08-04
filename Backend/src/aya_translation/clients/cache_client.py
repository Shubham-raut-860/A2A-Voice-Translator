"""
clients/cache_client.py
~~~~~~~~~~~~~~~~~~~~~~~
Abstract CacheBackend protocol + concrete implementations.

v1: LRUCacheBackend (in-process, cachetools TTLCache)
v2: RedisCacheBackend (redis.asyncio) — stub included, activated via CACHE_BACKEND=redis

The cache key is always a SHA-256 hash of (source_text + source_lang + target_lang + model_key).
Key generation lives in TranslationService, not here. This client is pure I/O.
"""

from __future__ import annotations

import hashlib
import threading
from typing import Protocol, runtime_checkable

import structlog
from cachetools import TTLCache

logger = structlog.get_logger(__name__)


# ── Cache key utility ─────────────────────────────────────────────────────────

def build_cache_key(
    source_text: str,
    source_lang: str,
    target_lang: str,
    model_key: str,
) -> str:
    """
    Deterministic SHA-256 cache key for a translation request.

    The key is computed from the exact tuple of inputs so any change in
    text, language pair, or model produces a different cache entry.
    """
    raw = f"{source_text}|{source_lang}|{target_lang}|{model_key}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


# ── Protocol ──────────────────────────────────────────────────────────────────

@runtime_checkable
class CacheBackend(Protocol):
    """
    Abstract interface for the translation cache.

    Implementations must be thread-safe and handle their own TTL logic.
    All methods are synchronous in v1 (LRU is in-process).
    The interface is designed to be async-compatible if Redis is added.
    """

    def get(self, key: str) -> str | None:
        """Return cached translated text, or None on miss / expired."""
        ...

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        """Store translated text with a TTL. Silently overwrites existing entries."""
        ...

    def delete(self, key: str) -> None:
        """Remove an entry from the cache. No-op if not present."""
        ...

    def clear(self) -> None:
        """Flush all entries. Used in tests."""
        ...


# ── LRU Implementation (v1 default) ──────────────────────────────────────────

class LRUCacheBackend:
    """
    Thread-safe in-process LRU cache backed by cachetools.TTLCache.

    TTLCache evicts entries after `ttl_seconds` AND evicts LRU entries
    when `max_size` is reached. Both behaviors apply simultaneously.

    Thread safety: a threading.Lock wraps all TTLCache operations because
    FastAPI may process concurrent requests in different threads (depending
    on the event loop executor).
    """

    def __init__(self, max_size: int = 1000, ttl_seconds: int = 86_400) -> None:
        self._cache: TTLCache[str, str] = TTLCache(
            maxsize=max_size,
            ttl=ttl_seconds,
        )
        self._lock = threading.Lock()
        logger.info(
            "lru_cache_initialized",
            max_size=max_size,
            ttl_seconds=ttl_seconds,
        )

    def get(self, key: str) -> str | None:
        with self._lock:
            value = self._cache.get(key)
        if value is not None:
            logger.debug("cache_hit", key_prefix=key[:12])
        return value

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        # TTLCache uses the TTL set at construction time; per-entry TTL is not
        # supported. The ttl_seconds param is accepted for interface compatibility.
        with self._lock:
            self._cache[key] = value
        logger.debug("cache_set", key_prefix=key[:12])

    def delete(self, key: str) -> None:
        with self._lock:
            self._cache.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()
        logger.debug("cache_cleared")

    @property
    def size(self) -> int:
        with self._lock:
            return len(self._cache)


# ── Redis stub (v2, not implemented) ─────────────────────────────────────────

class RedisCacheBackend:
    """
    Redis-backed cache for multi-replica deployments.

    NOT IMPLEMENTED in v1. Raises NotImplementedError on all calls.
    Activate by setting CACHE_BACKEND=redis in .env.

    When implementing:
      - Use `redis.asyncio` (aioredis) for async Redis access.
      - Store values as JSON strings.
      - Use Redis SETEX for per-entry TTL (unlike LRU, Redis supports it natively).
      - All methods become async — update CacheBackend protocol accordingly.
    """

    def __init__(self, redis_url: str) -> None:
        self._redis_url = redis_url
        logger.warning(
            "redis_cache_not_implemented",
            message="RedisCacheBackend is a stub. Falling back is not automatic — "
                    "set CACHE_BACKEND=lru or implement this class.",
        )

    def get(self, key: str) -> str | None:
        raise NotImplementedError("RedisCacheBackend is not implemented in v1")

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        raise NotImplementedError("RedisCacheBackend is not implemented in v1")

    def delete(self, key: str) -> None:
        raise NotImplementedError("RedisCacheBackend is not implemented in v1")

    def clear(self) -> None:
        raise NotImplementedError("RedisCacheBackend is not implemented in v1")


# ── Factory ───────────────────────────────────────────────────────────────────

def create_cache_backend(
    backend: str,
    max_size: int = 1000,
    ttl_seconds: int = 86_400,
    redis_url: str = "redis://localhost:6379/0",
) -> LRUCacheBackend | RedisCacheBackend:
    """
    Instantiate the correct cache backend based on the CACHE_BACKEND env var.

    Called once during app lifespan; result stored on app.state.
    """
    if backend == "lru":
        return LRUCacheBackend(max_size=max_size, ttl_seconds=ttl_seconds)
    elif backend == "redis":
        return RedisCacheBackend(redis_url=redis_url)
    else:
        raise ValueError(f"Unknown cache backend: {backend!r}. Must be 'lru' or 'redis'.")
