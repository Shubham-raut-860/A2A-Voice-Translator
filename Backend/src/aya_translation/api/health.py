"""
api/health.py
~~~~~~~~~~~~~
Routes: GET /health  and  GET /ready

These routes are intentionally outside the /api/v1/ prefix
so orchestrators (Docker, Cloud Run, k8s) can probe them
without versioning concerns.
"""

from __future__ import annotations

from datetime import datetime, timezone

import structlog
from fastapi import APIRouter, Request, Response

from aya_translation.db.engine import check_db_connection

logger = structlog.get_logger(__name__)

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    summary="Liveness probe",
    description="Returns 200 if the process is alive. Used by Docker/Cloud Run restart policies.",
    include_in_schema=True,
)
async def health() -> dict:
    return {
        "status": "ok",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get(
    "/ready",
    summary="Readiness probe",
    description=(
        "Returns 200 if the service is ready to handle requests. "
        "Checks: DB connectivity (SELECT 1) and Cohere API key presence. "
        "Returns 503 if any check fails."
    ),
    include_in_schema=True,
)
async def ready(request: Request, response: Response) -> dict:
    checks: dict[str, str] = {}
    all_ok = True

    # ── DB check ──────────────────────────────────────────────────────────────
    try:
        engine = request.app.state.engine
        db_ok = await check_db_connection(engine)
        checks["db"] = "ok" if db_ok else "error: connection failed"
        if not db_ok:
            all_ok = False
    except Exception as exc:
        checks["db"] = f"error: {exc}"
        all_ok = False

    # ── Cohere key check ──────────────────────────────────────────────────────
    try:
        cohere_client = request.app.state.cohere_client
        key_present = cohere_client.is_api_key_present()
        checks["cohere_key"] = "present" if key_present else "missing"
        if not key_present:
            all_ok = False
    except Exception as exc:
        checks["cohere_key"] = f"error: {exc}"
        all_ok = False

    status_label = "ready" if all_ok else "not_ready"
    if not all_ok:
        response.status_code = 503

    logger.debug("readiness_check", status=status_label, checks=checks)

    return {
        "status": status_label,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "checks": checks,
    }
