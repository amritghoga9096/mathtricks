"""API router aggregation — /api/v1/* groups mount here (spec §20)."""

from fastapi import APIRouter

from app.api.health import router as health_router
from app.modules.auth.router import router as auth_router

api_router = APIRouter()
api_router.include_router(health_router)  # /healthz, /readyz
api_router.include_router(auth_router)  # /api/v1/auth/*


@api_router.get("/api/v1/ping", tags=["system"])
def ping() -> dict:
    """Minimal connectivity check for clients and CI."""
    return {"status": "pong", "api_version": "v1"}
