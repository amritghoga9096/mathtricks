"""Admin email outbox viewer (Phase 16, D-063)."""

from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from starlette.templating import Jinja2Templates

from app.db.models.email_outbox import EmailOutbox
from app.db.models.user import User
from app.db.session import get_db
from app.modules.admin.deps import admin_scope, csrf_origin_check, require_admin_permission
from app.modules.audit.service import write_audit
from app.modules.email import outbox
from app.modules.site.branding import install_branding

router = APIRouter(tags=["admin-email"])

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates" / "admin"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
install_branding(templates)

email_dep = [Depends(require_admin_permission("settings.manage"))]
email_post_dep = email_dep + [Depends(csrf_origin_check)]

NAV = [
    ("dashboard", "/admin/", "Dashboard"),
    ("orgs", "/admin/orgs", "Organizations"),
    ("users", "/admin/users", "Users"),
    ("content", "/admin/content", "Content"),
    ("questions", "/admin/questions", "Questions"),
    ("pages", "/admin/pages", "Pages"),
    ("blog", "/admin/blog", "Blog"),
    ("messages", "/admin/messages", "Messages"),
    ("outbox", "/admin/outbox", "Email outbox"),
    ("levels", "/admin/levels", "Levels"),
    ("badges", "/admin/badges", "Rewards"),
    ("roles", "/admin/roles", "Roles"),
    ("audit", "/admin/audit", "Audit log"),
    ("settings", "/admin/settings", "Settings"),
    ("secrets", "/admin/secrets", "Secrets vault"),
    ("flags", "/admin/flags", "Feature flags"),
]

_STATUSES = ("queued", "sending", "sent", "failed")


def _page(request: Request, ctx: dict, status: int = 200) -> HTMLResponse:
    payload = {**ctx, **admin_scope(request), "request": request, "nav": NAV, "active": "outbox"}
    return templates.TemplateResponse(
        request, "outbox_list.html", payload, status_code=status
    )


@router.get("/admin/outbox", response_class=HTMLResponse, dependencies=email_dep)
def outbox_list(
    request: Request,
    db: Session = Depends(get_db),
    saved: str | None = None,
    error: str | None = None,
) -> HTMLResponse:
    status = request.query_params.get("status") or "all"
    if status not in (*_STATUSES, "all"):
        status = "all"

    stmt = select(EmailOutbox)
    if status != "all":
        stmt = stmt.where(EmailOutbox.status == status)
    rows = list(
        db.execute(
            stmt.order_by(EmailOutbox.created_at.desc()).limit(200)
        )
        .scalars()
        .all()
    )
    counts = {
        key: db.execute(
            select(func.count())
            .select_from(EmailOutbox)
            .where(EmailOutbox.status == key)
        ).scalar_one()
        for key in _STATUSES
    }
    return _page(
        request,
        {
            "rows": rows,
            "counts": counts,
            "status_filter": status,
            "statuses": _STATUSES,
            "saved": saved,
            "error": error,
        },
    )


@router.post(
    "/admin/outbox/drain",
    dependencies=email_post_dep,
    response_class=RedirectResponse,
    response_model=None,
)
def outbox_drain(
    request: Request,
    user: User = Depends(require_admin_permission("settings.manage")),
) -> RedirectResponse:
    summary = outbox.drain(limit=25)
    write_audit(
        action="email.outbox.drain",
        actor_user_id=str(user.id),
        actor_ip=request.client.host if request.client else None,
        entity_type="email_outbox",
        after=summary,
        request_id=getattr(request.state, "request_id", None),
    )
    return RedirectResponse(
        f"/admin/outbox?saved=sent+{summary['sent']},+failed+{summary['failed']}",
        status_code=303,
    )


@router.post(
    "/admin/outbox/{email_id}/retry",
    dependencies=email_post_dep,
    response_class=RedirectResponse,
    response_model=None,
)
def outbox_retry(
    request: Request,
    email_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin_permission("settings.manage")),
) -> RedirectResponse:
    import uuid as uuid_lib

    try:
        target = uuid_lib.UUID(email_id)
    except ValueError:
        return RedirectResponse("/admin/outbox?error=Unknown+email", status_code=303)

    if not outbox.retry_now(db, target):
        return RedirectResponse(
            "/admin/outbox?error=Nothing+to+retry", status_code=303
        )
    write_audit(
        action="email.outbox.retry",
        actor_user_id=str(user.id),
        actor_ip=request.client.host if request.client else None,
        entity_type="email_outbox",
        entity_id=email_id,
        request_id=getattr(request.state, "request_id", None),
    )
    return RedirectResponse("/admin/outbox?saved=requeued", status_code=303)
