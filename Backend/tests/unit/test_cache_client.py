"""
tests/unit/test_cache_client.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Unit tests for LRUCacheBackend.
"""

from __future__ import annotations

import time

import pytest

from aya_translation.clients.cache_client import LRUCacheBackend, build_cache_key


def test_cache_key_is_deterministic():
    k1 = build_cache_key("hello", "en", "hi", "aya-23-35b")
    k2 = build_cache_key("hello", "en", "hi", "aya-23-35b")
    assert k1 == k2


def test_cache_key_differs_on_text_change():
    k1 = build_cache_key("hello", "en", "hi", "aya-23-35b")
    k2 = build_cache_key("world", "en", "hi", "aya-23-35b")
    assert k1 != k2


def test_cache_key_differs_on_model_change():
    k1 = build_cache_key("hello", "en", "hi", "aya-23-8b")
    k2 = build_cache_key("hello", "en", "hi", "aya-23-35b")
    assert k1 != k2


def test_set_and_get():
    cache = LRUCacheBackend(max_size=10, ttl_seconds=60)
    cache.set("key1", "translated_value", ttl_seconds=60)
    assert cache.get("key1") == "translated_value"


def test_miss_returns_none():
    cache = LRUCacheBackend(max_size=10, ttl_seconds=60)
    assert cache.get("nonexistent") is None


def test_delete_removes_entry():
    cache = LRUCacheBackend(max_size=10, ttl_seconds=60)
    cache.set("key1", "value", ttl_seconds=60)
    cache.delete("key1")
    assert cache.get("key1") is None


def test_clear_removes_all_entries():
    cache = LRUCacheBackend(max_size=10, ttl_seconds=60)
    cache.set("k1", "v1", ttl_seconds=60)
    cache.set("k2", "v2", ttl_seconds=60)
    cache.clear()
    assert cache.size == 0


def test_lru_eviction_on_max_size():
    cache = LRUCacheBackend(max_size=2, ttl_seconds=3600)
    cache.set("k1", "v1", ttl_seconds=3600)
    cache.set("k2", "v2", ttl_seconds=3600)
    cache.set("k3", "v3", ttl_seconds=3600)  # should evict k1 (LRU)
    assert cache.size == 2
    assert cache.get("k3") == "v3"
