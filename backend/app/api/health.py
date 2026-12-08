"""Health and readiness endpoints."""

import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.db.redis import check_redis
from app.db.session import check_database

logger = logging.getLogger("app.health")
router = APIRouter(tags=["health"])
settings = get_settings()


@router.get("/healthz")
def healthz() -> dict:
    """Liveness — process is up. No dependencies checked."""
    return {"status": "ok", "service": settings.app_name}


@router.get("/readyz")
def readyz() -> JSONResponse:
    """Readiness — dependencies reachable. 503 if any check fails."""
    checks: dict[str, str] = {}
    try:
        check_database()
        checks["database"] = "ok"
    except Exception as exc:  # noqa: BLE001 — report any failure uniformly
        logger.warning("readiness database failed: %s", type(exc).__name__)
        checks["database"] = "error"

    try:
        check_redis()
        checks["redis"] = "ok"
    except Exception as exc:  # noqa: BLE001
        logger.warning("readiness redis failed: %s", type(exc).__name__)
        checks["redis"] = "error"

    all_ok = all(v == "ok" for v in checks.values())
    return JSONResponse(
        status_code=200 if all_ok else 503,
        content={"status": "ready" if all_ok else "not_ready", "checks": checks},
    )
