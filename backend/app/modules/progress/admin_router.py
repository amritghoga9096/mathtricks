"""Admin level management pages — /admin/levels (Phase 7).

All writes require `content.manage` + CSRF origin check; all writes are
audited (content.level_*).
"""

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.templating import Jinja2Templates

from app.core.exceptions import AppError
from app.db.models.content import ContentNode
from app.db.models.progress import Level
from app.db.models.user import User
from app.db.session import SessionLocal
from app.modules.admin.deps import admin_scope, csrf_origin_check, require_admin_permission
from app.modules.auth.deps import get_request_context
from app.modules.content.repositories import list_all_nodes
from app.modules.progress import repositories as repo
from app.modules.progress import service
from app.modules.site.branding import install_branding

router = APIRouter(tags=["admin-levels"])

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
    ctx = {**ctx, **admin_scope(request), "request": request, "nav": NAV, "active": "levels"}
    return templates.TemplateResponse(request, name, ctx, status_code=status)


def _redirect(location: str) -> RedirectResponse:
    return RedirectResponse(location, status_code=303)


def _int(raw: str, field: str, default: int | None = None) -> int | None:
    raw = (raw or "").strip()
    if not raw:
        return default
    try:
        return int(float(raw))
    except ValueError:
        raise AppError(
            400, "validation_error", f"{field} must be a number"
        ) from None


def _form_config(
    node_id: str,
    name: str,
    description: str,
    display_order: str,
    question_count: str,
    time_limit_seconds: str,
    min_accuracy_pct: str,
    min_passing_score: str,
    required_attempts: str,
    max_retries: str,
    xp_reward: str,
    coin_reward: str,
    availability: str,
    unlock_mode: str,
    prereq_levels: list[str] | None,
    score_level: str,
    min_score: str,
) -> dict:
    try:
        nid = uuid.UUID(node_id)
    except ValueError:
        raise AppError(400, "invalid_node", "Select a valid topic") from None

    mode = (unlock_mode or "always").strip()
    rule: dict = {}
    if mode == "prerequisites":
        rule = {
            "mode": "prerequisites",
            "levels": [str(p) for p in (prereq_levels or []) if p],
        }
        if not rule["levels"]:
            raise AppError(
                400, "validation_error",
                "Pick at least one prerequisite level",
            )
    elif mode == "score":
        if not score_level:
            raise AppError(
                400, "validation_error", "Pick the score source level"
            )
        rule = {
            "mode": "score",
            "level_id": score_level,
            "min_score": _int(min_score, "Min score", 0) or 0,
        }
    elif mode != "always":
        raise AppError(400, "validation_error", "Unknown unlock mode")

    return {
        "node_id": nid,
        "name": name,
        "description": (description or "").strip() or None,
        "display_order": _int(display_order, "Display order", 0) or 0,
        "question_count": _int(question_count, "Question count", 10) or 1,
        "time_limit_seconds": _int(time_limit_seconds, "Time limit"),
        "min_accuracy_pct": _int(min_accuracy_pct, "Min accuracy", 70) or 0,
        "min_passing_score": _int(min_passing_score, "Min score", 1) or 0,
        "required_attempts": _int(required_attempts, "Required attempts", 1) or 1,
        "max_retries": _int(max_retries, "Max retries"),
        "xp_reward": _int(xp_reward, "XP reward", 0) or 0,
        "coin_reward": _int(coin_reward, "Coin reward", 0) or 0,
        "availability": (availability or "always").strip(),
        "unlock_rule": rule,
    }


def _form_ctx(nodes: list[ContentNode], levels: list[Level], **extra) -> dict:
    return {
        "nodes": sorted(nodes, key=lambda n: (n.type, n.title)),
        "levels": sorted(levels, key=lambda lv: (lv.display_order, lv.name)),
        "unlock_modes": ["always", "prerequisites", "score"],
        **extra,
    }


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------


@router.get("/admin/levels", dependencies=content_dep)
def levels_home(request: Request, error: str | None = None):
    db = SessionLocal()
    try:
        # D-132: unscoped, `list_levels` resolves to the platform view, so a
        # school could not see the levels it had just created.
        org_id = getattr(request.state, "organization_id", None)
        levels = repo.list_levels(db, organization_id=org_id)
        node_map = {n.id: n for n in list_all_nodes(db, org_id)}
        return _page(
            request,
            "levels_list.html",
            {"levels": levels, "node_map": node_map, "error": error},
        )
    finally:
        db.close()


@router.get("/admin/levels/new", dependencies=content_dep)
def level_create_form(
    request: Request, error: str | None = None, node: str | None = None
):
    db = SessionLocal()
    try:
        org_id = getattr(request.state, "organization_id", None)
        return _page(
            request,
            "level_form.html",
            _form_ctx(
                list_all_nodes(db, org_id),
                repo.list_levels(db, organization_id=org_id),
                level=None,
                preselect_node=node or "",
                error=error,
            ),
        )
    finally:
        db.close()


@router.post("/admin/levels/new", dependencies=content_post_dep)
def level_create(
    request: Request,
    node_id: str = Form(...),
    name: str = Form(...),
    description: str = Form(default=""),
    display_order: str = Form(default="0"),
    question_count: str = Form(default="10"),
    time_limit_seconds: str = Form(default=""),
    min_accuracy_pct: str = Form(default="70"),
    min_passing_score: str = Form(default="1"),
    required_attempts: str = Form(default="1"),
    max_retries: str = Form(default=""),
    xp_reward: str = Form(default="0"),
    coin_reward: str = Form(default="0"),
    availability: str = Form(default="always"),
    unlock_mode: str = Form(default="always"),
    prereq_levels: list[str] | None = Form(default=None),
    score_level: str = Form(default=""),
    min_score: str = Form(default=""),
    admin: User = Depends(require_admin_permission("content.manage")),
):
    ctx = get_request_context(request)
    db = SessionLocal()
    try:
        config = _form_config(
            node_id, name, description, display_order, question_count,
            time_limit_seconds, min_accuracy_pct, min_passing_score,
            required_attempts, max_retries, xp_reward, coin_reward,
            availability, unlock_mode, prereq_levels, score_level, min_score,
        )
        level = service.create_level(db, admin, ctx=ctx, **config)
        return _redirect(f"/admin/levels/{level.id}")
    except AppError as exc:
        return _redirect(
            f"/admin/levels/new?error={exc.message}"
            + (
                f" — {'; '.join(exc.details)}"
                if isinstance(exc.details, list)
                else ""
            )
        )
    finally:
        db.close()


@router.get("/admin/levels/{level_id}", dependencies=content_dep)
def level_detail(
    request: Request,
    level_id: str,
    error: str | None = None,
    saved: str | None = None,
):
    db = SessionLocal()
    try:
        try:
            lid = uuid.UUID(level_id)
        except ValueError:
            return _redirect("/admin/levels")
        org_id = getattr(request.state, "organization_id", None)
        level = repo.get_level(db, lid, org_id)
        if level is None:
            return _redirect("/admin/levels")
        prereq_ids = set(repo.get_prereq_ids(db, lid))
        return _page(
            request,
            "level_form.html",
            _form_ctx(
                list_all_nodes(db, org_id),
                [
                    lv
                    for lv in repo.list_levels(db, organization_id=org_id)
                    if lv.id != lid
                ],
                level=level,
                prereq_ids=prereq_ids,
                error=error,
                saved=saved,
            ),
        )
    finally:
        db.close()


@router.post("/admin/levels/{level_id}", dependencies=content_post_dep)
def level_update(
    request: Request,
    level_id: str,
    node_id: str = Form(...),
    name: str = Form(...),
    description: str = Form(default=""),
    display_order: str = Form(default="0"),
    question_count: str = Form(default="10"),
    time_limit_seconds: str = Form(default=""),
    min_accuracy_pct: str = Form(default="70"),
    min_passing_score: str = Form(default="1"),
    required_attempts: str = Form(default="1"),
    max_retries: str = Form(default=""),
    xp_reward: str = Form(default="0"),
    coin_reward: str = Form(default="0"),
    availability: str = Form(default="always"),
    unlock_mode: str = Form(default="always"),
    prereq_levels: list[str] | None = Form(default=None),
    score_level: str = Form(default=""),
    min_score: str = Form(default=""),
    admin: User = Depends(require_admin_permission("content.manage")),
):
    ctx = get_request_context(request)
    db = SessionLocal()
    try:
        lid = uuid.UUID(level_id)
        config = _form_config(
            node_id, name, description, display_order, question_count,
            time_limit_seconds, min_accuracy_pct, min_passing_score,
            required_attempts, max_retries, xp_reward, coin_reward,
            availability, unlock_mode, prereq_levels, score_level, min_score,
        )
        service.update_level(db, admin, lid, ctx=ctx, **config)
        return _redirect(f"/admin/levels/{lid}?saved=updated")
    except (ValueError, AppError) as exc:
        message = exc.message if isinstance(exc, AppError) else "Invalid level"
        return _redirect(f"/admin/levels/{level_id}?error={message}")
    finally:
        db.close()


def _status_change(request: Request, level_id: str, status: str):
    db = SessionLocal()
    try:
        from app.modules.admin.deps import get_admin_user

        user = get_admin_user(request)
        service.set_level_status(
            db, user, uuid.UUID(level_id), status,
            get_request_context(request),
        )
        return _redirect(f"/admin/levels/{level_id}?saved={status}")
    except AppError as exc:
        return _redirect(f"/admin/levels/{level_id}?error={exc.message}")
    finally:
        db.close()


@router.post("/admin/levels/{level_id}/publish", dependencies=content_post_dep)
def level_publish(request: Request, level_id: str):
    return _status_change(request, level_id, "published")


@router.post("/admin/levels/{level_id}/unpublish", dependencies=content_post_dep)
def level_unpublish(request: Request, level_id: str):
    return _status_change(request, level_id, "draft")


@router.post("/admin/levels/{level_id}/delete", dependencies=content_post_dep)
def level_delete(request: Request, level_id: str):
    db = SessionLocal()
    try:
        from app.modules.admin.deps import get_admin_user

        user = get_admin_user(request)
        service.delete_level(
            db, user, uuid.UUID(level_id), get_request_context(request)
        )
        return _redirect("/admin/levels")
    except (ValueError, AppError) as exc:
        message = exc.message if isinstance(exc, AppError) else "Invalid level"
        return _redirect(f"/admin/levels/{level_id}?error={message}")
    finally:
        db.close()
