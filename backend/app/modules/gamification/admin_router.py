"""Admin badges & achievements pages — /admin/badges, /admin/achievements
(Phase 8). Gated `content.manage` + CSRF; audited gamification.*.
"""

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.templating import Jinja2Templates

from app.core.exceptions import AppError
from app.db.models.gamification import Achievement, Badge
from app.db.models.user import User
from app.db.session import SessionLocal
from app.modules.admin.deps import admin_scope, csrf_origin_check, require_admin_permission
from app.modules.auth.deps import get_request_context
from app.modules.gamification import repositories as repo
from app.modules.gamification import service
from app.modules.site.branding import install_branding

router = APIRouter(tags=["admin-rewards"])

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates" / "admin"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
install_branding(templates)

content_dep = [Depends(require_admin_permission("content.manage"))]
content_post_dep = content_dep + [Depends(csrf_origin_check)]

NAV = [
    ("dashboard", "/admin/", "Dashboard"),
    ("orgs", "/admin/orgs", "Organizations"),
    ("users", "/admin/users", "Users"),
    ("content", "/admin/content", "Content"),
    ("questions", "/admin/questions", "Questions"),
    ("levels", "/admin/levels", "Levels"),
    ("badges", "/admin/badges", "Rewards"),
    ("roles", "/admin/roles", "Roles"),
    ("audit", "/admin/audit", "Audit log"),
    ("settings", "/admin/settings", "Settings"),
    ("secrets", "/admin/secrets", "Secrets vault"),
    ("flags", "/admin/flags", "Feature flags"),
]


def _page(request: Request, name: str, ctx: dict, status: int = 200) -> HTMLResponse:
    ctx = {**ctx, **admin_scope(request), "request": request, "nav": NAV, "active": "badges"}
    return templates.TemplateResponse(request, name, ctx, status_code=status)


def _redirect(location: str) -> RedirectResponse:
    return RedirectResponse(location, status_code=303)


def _cfg(
    key: str,
    name: str,
    description: str,
    icon_url: str,
    tier: str,
    condition: str,
    status: str,
    display_order: str,
) -> dict:
    def _int(raw: str, field: str, default: int) -> int:
        raw = (raw or "").strip()
        if not raw:
            return default
        try:
            return int(float(raw))
        except ValueError:
            raise AppError(400, "validation_error", f"{field} must be a number") from None

    return {
        "key": key,
        "name": name,
        "description": (description or "").strip() or None,
        "icon_url": (icon_url or "").strip() or None,
        "tier": _int(tier, "Tier", 1),
        "condition_raw": (condition or "").strip() or {},
        "status": (status or "draft").strip(),
        "display_order": _int(display_order, "Display order", 0),
    }


# ---------------------------------------------------------------------------
# Badges
# ---------------------------------------------------------------------------


@router.get("/admin/badges", dependencies=content_dep)
def badges_home(request: Request, error: str | None = None, saved: str | None = None):
    db = SessionLocal()
    try:
        return _page(
            request,
            "rewards_list.html",
            {
                "badges": repo.list_badges(
                    db, organization_id=getattr(request.state, "organization_id", None)
                ),
                "achievements": repo.list_achievements(
                    db, organization_id=getattr(request.state, "organization_id", None)
                ),
                "error": error,
                "saved": saved,
            },
        )
    finally:
        db.close()


def _form_ctx(db, badge=None, achievement=None, error=None):
    import json as _json

    raw = {}
    if badge is not None:
        raw = badge.condition or {}
    elif achievement is not None:
        raw = achievement.condition or {}
    return {
        "badge": badge,
        "achievement": achievement,
        "condition_text": _json.dumps(raw) if raw else '{"type": "streak_days", "value": 7}',
        "condition_types": ["streak_days", "xp_total", "levels_completed"],
        "statuses": ["draft", "published"],
        "error": error,
    }


@router.get("/admin/badges/new", dependencies=content_dep)
def badge_create_form(request: Request, error: str | None = None):
    db = SessionLocal()
    try:
        return _page(request, "reward_form.html", _form_ctx(db, error=error))
    finally:
        db.close()


@router.post("/admin/badges/new", dependencies=content_post_dep)
def badge_create(
    request: Request,
    key: str = Form(...),
    name: str = Form(...),
    description: str = Form(default=""),
    icon_url: str = Form(default=""),
    tier: str = Form(default="1"),
    condition: str = Form(default=""),
    status: str = Form(default="draft"),
    display_order: str = Form(default="0"),
    admin: User = Depends(require_admin_permission("content.manage")),
):
    ctx = get_request_context(request)
    db = SessionLocal()
    try:
        badge = service.create_badge(
            db,
            admin,
            ctx=ctx,
            **_cfg(
                key,
                name,
                description,
                icon_url,
                tier,
                condition,
                status,
                display_order,
            ),
        )
        return _redirect(f"/admin/badges/{badge.id}?saved=created")
    except AppError as exc:
        return _redirect(f"/admin/badges/new?error={exc.message}")
    finally:
        db.close()


@router.get("/admin/badges/{badge_id}", dependencies=content_dep)
def badge_detail(
    request: Request,
    badge_id: str,
    error: str | None = None,
    saved: str | None = None,
):
    db = SessionLocal()
    try:
        try:
            bid = uuid.UUID(badge_id)
        except ValueError:
            return _redirect("/admin/badges")
        badge = repo.get_badge(db, bid, getattr(request.state, "organization_id", None))
        if badge is None:
            return _redirect("/admin/badges")
        return _page(
            request,
            "reward_form.html",
            {**_form_ctx(db, badge=badge, error=error), "saved": saved},
        )
    finally:
        db.close()


@router.post("/admin/badges/{badge_id}", dependencies=content_post_dep)
def badge_update(
    request: Request,
    badge_id: str,
    key: str = Form(...),
    name: str = Form(...),
    description: str = Form(default=""),
    icon_url: str = Form(default=""),
    tier: str = Form(default="1"),
    condition: str = Form(default=""),
    status: str = Form(default="draft"),
    display_order: str = Form(default="0"),
    admin: User = Depends(require_admin_permission("content.manage")),
):
    ctx = get_request_context(request)
    db = SessionLocal()
    try:
        service.update_badge(
            db,
            admin,
            uuid.UUID(badge_id),
            ctx=ctx,
            **_cfg(
                key,
                name,
                description,
                icon_url,
                tier,
                condition,
                status,
                display_order,
            ),
        )
        return _redirect(f"/admin/badges/{badge_id}?saved=updated")
    except (ValueError, AppError) as exc:
        message = exc.message if isinstance(exc, AppError) else "Invalid badge"
        return _redirect(f"/admin/badges/{badge_id}?error={message}")
    finally:
        db.close()


@router.post("/admin/badges/{badge_id}/delete", dependencies=content_post_dep)
def badge_delete(request: Request, badge_id: str):
    db = SessionLocal()
    try:
        from app.modules.admin.deps import get_admin_user

        service.delete_definition(
            db,
            get_admin_user(request),
            Badge,
            uuid.UUID(badge_id),
            ctx=get_request_context(request),
            entity="badge",
        )
        return _redirect("/admin/badges?saved=deleted")
    except (ValueError, AppError) as exc:
        message = exc.message if isinstance(exc, AppError) else "Invalid badge"
        return _redirect(f"/admin/badges?error={message}")
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Achievements
# ---------------------------------------------------------------------------


@router.get("/admin/achievements/new", dependencies=content_dep)
def achievement_create_form(request: Request, error: str | None = None):
    db = SessionLocal()
    try:
        return _page(request, "reward_form.html", _form_ctx(db, error=error))
    finally:
        db.close()


@router.post("/admin/achievements/new", dependencies=content_post_dep)
def achievement_create(
    request: Request,
    key: str = Form(...),
    name: str = Form(...),
    description: str = Form(default=""),
    icon_url: str = Form(default=""),
    tier: str = Form(default="1"),
    condition: str = Form(default=""),
    status: str = Form(default="draft"),
    display_order: str = Form(default="0"),
    admin: User = Depends(require_admin_permission("content.manage")),
):
    ctx = get_request_context(request)
    db = SessionLocal()
    try:
        ach = service.create_achievement(
            db,
            admin,
            ctx=ctx,
            **_cfg(
                key,
                name,
                description,
                icon_url,
                tier,
                condition,
                status,
                display_order,
            ),
        )
        return _redirect(f"/admin/achievements/{ach.id}?saved=created")
    except AppError as exc:
        return _redirect(f"/admin/achievements/new?error={exc.message}")
    finally:
        db.close()


@router.get("/admin/achievements/{achievement_id}", dependencies=content_dep)
def achievement_detail(
    request: Request,
    achievement_id: str,
    error: str | None = None,
    saved: str | None = None,
):
    db = SessionLocal()
    try:
        try:
            aid = uuid.UUID(achievement_id)
        except ValueError:
            return _redirect("/admin/badges")
        ach = repo.get_achievement(db, aid, getattr(request.state, "organization_id", None))
        if ach is None:
            return _redirect("/admin/badges")
        return _page(
            request,
            "reward_form.html",
            {**_form_ctx(db, achievement=ach, error=error), "saved": saved},
        )
    finally:
        db.close()


@router.post("/admin/achievements/{achievement_id}", dependencies=content_post_dep)
def achievement_update(
    request: Request,
    achievement_id: str,
    key: str = Form(...),
    name: str = Form(...),
    description: str = Form(default=""),
    icon_url: str = Form(default=""),
    tier: str = Form(default="1"),
    condition: str = Form(default=""),
    status: str = Form(default="draft"),
    display_order: str = Form(default="0"),
    admin: User = Depends(require_admin_permission("content.manage")),
):
    ctx = get_request_context(request)
    db = SessionLocal()
    try:
        service.update_achievement(
            db,
            admin,
            uuid.UUID(achievement_id),
            ctx=ctx,
            **_cfg(
                key,
                name,
                description,
                icon_url,
                tier,
                condition,
                status,
                display_order,
            ),
        )
        return _redirect(f"/admin/achievements/{achievement_id}?saved=updated")
    except (ValueError, AppError) as exc:
        message = exc.message if isinstance(exc, AppError) else "Invalid achievement"
        return _redirect(f"/admin/achievements/{achievement_id}?error={message}")
    finally:
        db.close()


@router.post(
    "/admin/achievements/{achievement_id}/delete",
    dependencies=content_post_dep,
)
def achievement_delete(request: Request, achievement_id: str):
    db = SessionLocal()
    try:
        from app.modules.admin.deps import get_admin_user

        service.delete_definition(
            db,
            get_admin_user(request),
            Achievement,
            uuid.UUID(achievement_id),
            ctx=get_request_context(request),
            entity="achievement",
        )
        return _redirect("/admin/badges?saved=deleted")
    except (ValueError, AppError) as exc:
        message = exc.message if isinstance(exc, AppError) else "Invalid achievement"
        return _redirect(f"/admin/badges?error={message}")
    finally:
        db.close()
