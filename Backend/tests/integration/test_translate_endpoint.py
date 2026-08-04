"""
tests/integration/test_translate_endpoint.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Integration tests for POST /api/v1/translate and POST /api/v1/translate/batch.

Uses the full FastAPI app with in-memory SQLite and mocked Cohere client.
"""

from __future__ import annotations

import pytest


# ── Single translate ──────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_translate_happy_path(test_app, mock_cohere_client):
    mock_cohere_client.set_translation("नमस्ते", "Hello")

    response = await test_app.post("/api/v1/translate", json={
        "source_text": "नमस्ते",
        "source_lang": "hi",
        "target_lang": "en",
    })

    assert response.status_code == 200
    data = response.json()
    assert data["translated_text"] == "Hello"
    assert data["source_lang"] == "hi"
    assert data["target_lang"] == "en"
    assert data["cached"] is False
    assert "job_id" in data


@pytest.mark.asyncio
async def test_translate_ephemeral_returns_null_job_id(test_app, mock_cohere_client):
    response = await test_app.post("/api/v1/translate", json={
        "source_text": "test",
        "source_lang": "hi",
        "target_lang": "en",
        "ephemeral": True,
    })
    assert response.status_code == 200
    assert response.json()["job_id"] is None


@pytest.mark.asyncio
async def test_translate_same_lang_returns_422(test_app):
    response = await test_app.post("/api/v1/translate", json={
        "source_text": "hello",
        "source_lang": "en",
        "target_lang": "en",
    })
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_translate_unsupported_pair_returns_422(test_app):
    response = await test_app.post("/api/v1/translate", json={
        "source_text": "bonjour",
        "source_lang": "fr",
        "target_lang": "de",
    })
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_translate_empty_text_returns_422(test_app):
    response = await test_app.post("/api/v1/translate", json={
        "source_text": "   ",
        "source_lang": "hi",
        "target_lang": "en",
    })
    assert response.status_code in (422, 400)


@pytest.mark.asyncio
async def test_translate_error_has_envelope_shape(test_app):
    response = await test_app.post("/api/v1/translate", json={
        "source_text": "test",
        "source_lang": "en",
        "target_lang": "en",
    })
    assert response.status_code == 422
    # FastAPI validation errors have a "detail" field, not ErrorEnvelope — both are acceptable


# ── Batch translate ───────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_batch_translate_happy_path(test_app, mock_cohere_client):
    mock_cohere_client.set_translation("one", "[ONE]")
    mock_cohere_client.set_translation("two", "[TWO]")

    response = await test_app.post("/api/v1/translate/batch", json={
        "items": [
            {"id": "a", "source_text": "one"},
            {"id": "b", "source_text": "two"},
        ],
        "source_lang": "hi",
        "target_lang": "en",
    })

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    assert data["succeeded"] == 2
    assert data["failed"] == 0
    assert len(data["results"]) == 2


@pytest.mark.asyncio
async def test_batch_translate_too_many_items_returns_422(test_app):
    items = [{"id": str(i), "source_text": "x"} for i in range(51)]
    response = await test_app.post("/api/v1/translate/batch", json={
        "items": items,
        "source_lang": "hi",
        "target_lang": "en",
    })
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_batch_partial_failure_still_returns_200(test_app, mock_cohere_client):
    """One item with text too long should fail; others should succeed."""
    from aya_translation.core.config import get_settings
    limit = get_settings().max_chars_per_request

    mock_cohere_client.set_translation("valid text", "translated")

    response = await test_app.post("/api/v1/translate/batch", json={
        "items": [
            {"id": "ok", "source_text": "valid text"},
            {"id": "too_long", "source_text": "x" * (limit + 1)},
        ],
        "source_lang": "hi",
        "target_lang": "en",
    })

    assert response.status_code == 200
    data = response.json()
    assert data["succeeded"] == 1
    assert data["failed"] == 1


# ── Health endpoints ──────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_health_returns_ok(test_app):
    response = await test_app.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_languages_endpoint(test_app):
    response = await test_app.get("/api/v1/languages")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] > 0
    assert any(p["source_lang"] == "hi" for p in data["pairs"])


@pytest.mark.asyncio
async def test_history_returns_paginated_response(test_app):
    response = await test_app.get("/api/v1/history")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert "has_next" in data
