"""Unauthenticated liveness/readiness endpoint."""

from __future__ import annotations

import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.api.deps import DbDep, StorageDep
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


@router.get("/health/live")
def liveness() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health")
def health(db: DbDep, storage: StorageDep) -> JSONResponse:
    checks: dict[str, str] = {}
    try:
        db.health()
        checks["firestore"] = "ok"
    except Exception as exc:
        logger.warning("Health check: Firestore unavailable: %s", exc)
        checks["firestore"] = "unavailable"

    try:
        checks["storage"] = "ok" if storage.health() else "unavailable"
    except Exception:
        logger.warning("Health check: storage unavailable")
        checks["storage"] = "unavailable"

    healthy = all(value == "ok" for value in checks.values())
    payload = {"status": "ok" if healthy else "error", "version": settings.API_VERSION, "checks": checks}
    return JSONResponse(status_code=200 if healthy else 503, content=payload)
