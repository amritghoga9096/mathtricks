"""FastAPI application factory."""

import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.router import api_router
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.logging import setup_logging
from app.modules.admin.router import router as admin_router
from app.modules.content.admin_router import router as content_admin_router
from app.modules.content.api_router import router as content_api_router
from app.modules.gamification.admin_router import router as rewards_admin_router
from app.modules.gamification.api_router import (
    leaderboard_router as leaderboard_api_router,
)
from app.modules.gamification.api_router import router as rewards_api_router
from app.modules.progress.admin_router import router as levels_admin_router
from app.modules.progress.api_router import router as progress_api_router
from app.modules.sync.api_router import router as sync_api_router

logger = logging.getLogger("app.access")
settings = get_settings()


def create_app() -> FastAPI:
    setup_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url="/redoc" if settings.docs_enabled else None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):  # noqa: ANN001, ANN202
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        started = time.perf_counter()
        response = await call_next(request)
        duration_ms = (time.perf_counter() - started) * 1000
        logger.info(
            "%s %s -> %s (%.1fms)",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
            extra={"request_id": request_id},
        )
        response.headers["X-Request-ID"] = request_id
        return response

    register_error_handlers(app)
    app.include_router(api_router)
    app.include_router(content_api_router)  # /api/v1/math/*
    app.include_router(progress_api_router)  # /api/v1/progress/*
    app.include_router(rewards_api_router)  # /api/v1/me/rewards
    app.include_router(leaderboard_api_router)  # /api/v1/leaderboard
    app.include_router(sync_api_router)  # /api/v1/sync/*
    app.include_router(admin_router)  # /admin/* server-rendered SaaS
    app.include_router(content_admin_router)  # /admin/content, /admin/questions
    app.include_router(levels_admin_router)  # /admin/levels
    app.include_router(rewards_admin_router)  # /admin/badges, /admin/achievements
    return app


app = create_app()
