"""FastAPI application factory."""

import logging
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.api.router import api_router
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.logging import setup_logging
from app.core.security_headers import SecurityHeadersMiddleware
from app.modules.admin.router import router as admin_router
from app.modules.admin.switch_org import router as admin_switch_router
from app.modules.content.admin_router import router as content_admin_router
from app.modules.content.api_router import router as content_api_router
from app.modules.email.admin_router import router as email_admin_router
from app.modules.gamification.admin_router import router as rewards_admin_router
from app.modules.gamification.api_router import (
    leaderboard_router as leaderboard_api_router,
)
from app.modules.gamification.api_router import router as rewards_api_router
from app.modules.notifications.router import router as push_router
from app.modules.orgs.admin_router import router as orgs_admin_router
from app.modules.orgs.api_router import router as orgs_api_router
from app.modules.orgs.invite_pages import router as invite_router
from app.modules.payments.router import router as payments_router
from app.modules.progress.admin_router import router as levels_admin_router
from app.modules.progress.api_router import router as progress_api_router
from app.modules.site.admin_router import router as cms_admin_router
from app.modules.site.api_router import not_found_response
from app.modules.site.api_router import router as site_router
from app.modules.site.auth_pages import router as site_auth_router
from app.modules.sync.api_router import router as sync_api_router

logger = logging.getLogger("app.access")
settings = get_settings()


def _seed_cms_on_first_boot() -> None:
    """D-152: a fresh deploy must serve the site, not 404s.

    The markdown seed (D-057) was reachable only through an admin who had
    already logged in and found `/admin/cms/seed` — so on a fresh install
    the entire public nav (/, /features, /pricing, …) 404'd until somebody
    did, and nothing in DEPLOYMENT.md mentioned it. `tests/test_site.py`
    hid the gap by seeding in a fixture.

    Run it here when — and only when — there are no pages at all: an empty
    table is the one state where re-seeding cannot overwrite an editor's
    work (`seed_all` is idempotent by slug but updates in place). One
    transaction: a crash rolls back and the next boot retries, and a
    concurrent worker loses the unique-slug race loudly instead of
    half-seeding.

    Never fatal: a seed failure must not stop the API — the site was all
    404s yesterday; today it must still boot. It logs instead, loudly.
    """
    from sqlalchemy import func, select

    from app.db.models.site import Page
    from app.db.session import SessionLocal
    from app.modules.site.seed import seed_all

    db = SessionLocal()
    try:
        if db.scalar(select(func.count()).select_from(Page)) != 0:
            return
        counts = seed_all(db)
        db.commit()
        logger.info("cms_seeded_on_first_boot %s", counts)
    except Exception:  # noqa: BLE001 — never block startup on content
        db.rollback()
        logger.warning(
            "first-boot CMS seed failed; public pages may be missing "
            "(re-run from the admin UI: /admin/cms/seed)",
            exc_info=True,
        )
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _seed_cms_on_first_boot()
    yield


def create_app() -> FastAPI:
    setup_logging(settings.log_level)
    _assert_rls_in_production()

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url="/redoc" if settings.docs_enabled else None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
        lifespan=lifespan,
    )

    app.add_middleware(SecurityHeadersMiddleware)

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

    # Vendored assets (Phase 19, D-093): Tailwind/htmx/Alpine served from this
    # app instead of a CDN. See app/static/vendor/VENDOR.md for provenance.
    app.mount(
        "/static",
        StaticFiles(directory=Path(__file__).parent / "static"),
        name="static",
    )

    register_error_handlers(app)
    app.include_router(api_router)
    app.include_router(content_api_router)  # /api/v1/math/*
    app.include_router(progress_api_router)  # /api/v1/progress/*
    app.include_router(rewards_api_router)  # /api/v1/me/rewards
    app.include_router(leaderboard_api_router)  # /api/v1/leaderboard
    app.include_router(sync_api_router)  # /api/v1/sync/*
    app.include_router(payments_router)  # /api/v1/payments/* (D-171)
    app.include_router(orgs_api_router)  # /api/v1/orgs
    app.include_router(admin_router)  # /admin/* server-rendered SaaS
    app.include_router(admin_switch_router)  # /admin/switch-org (tenant switcher)
    app.include_router(content_admin_router)  # /admin/content, /admin/questions
    app.include_router(levels_admin_router)  # /admin/levels
    app.include_router(rewards_admin_router)  # /admin/badges, /admin/achievements
    app.include_router(cms_admin_router)  # /admin/pages, /admin/blog
    app.include_router(email_admin_router)  # /admin/outbox
    app.include_router(push_router)  # /api/v1/push/* (D-172)
    app.include_router(orgs_admin_router)  # /admin/orgs
    # Phase 16: account-completion pages that the auth emails link to.
    app.include_router(site_auth_router)  # /reset-password, /verify-email
    app.include_router(invite_router)  # /invite (org invitations)
    # Phase 15: public website last — it owns "/" and clean SEO paths.
    app.include_router(site_router)  # /, /features, /blog, /sitemap.xml …

    # Unmatched paths: the site renders an HTML 404 page (SEO + UX), while
    # /api, /admin and asset requests keep the JSON envelope.
    from starlette.exceptions import HTTPException as StarletteHTTPException

    previous_404 = app.exception_handlers.get(StarletteHTTPException)

    async def _routed_404(request: Request, exc: StarletteHTTPException):
        if exc.status_code == 404:
            return not_found_response(request)
        if previous_404 is not None:
            return previous_404(request, exc)
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": "error", "message": str(exc.detail)}},
        )

    app.add_exception_handler(StarletteHTTPException, _routed_404)
    return app


def _assert_rls_in_production() -> None:
    """Refuse to start in production with RLS structurally bypassed (D-087).

    Deliberately production-only: tests and local dev connect as `postgres`,
    which is superuser, and failing there would make the check unshippable.
    That is the same reason the check has to exist at all — see
    `app.db.rls.assert_rls_is_effective`.
    """
    if settings.environment != "production":
        return
    from app.db.rls import assert_rls_is_effective
    from app.db.session import engine

    try:
        with engine.connect() as conn:
            assert_rls_is_effective(conn)
    except RuntimeError:
        raise
    except Exception as exc:  # noqa: BLE001 — a DB that is not up yet is fatal anyway
        raise RuntimeError(
            f"Could not verify row-level security at startup: {exc}"
        ) from exc


app = create_app()
