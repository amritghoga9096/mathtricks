"""Tenant switcher — POST /admin/switch-org (Phase 17 slice 3, D-071).

Why a cookie instead of a query parameter on every link: there are six admin
nav bars and ~30 pages; threading `?org=` through all of them would be
touched-once-per-page forever. Why a cookie and not the session table: the
choice is a UI preference, not an authorization fact — membership is
re-validated on every single request by `resolve_admin_tenant`, so a stale or
forged cookie can only ever fall back to the platform view, never widen access.
"""

import html
import uuid

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.modules.admin.deps import (
    ORG_COOKIE_NAME,
    csrf_origin_check,
    get_admin_user,
)
from app.modules.auth import repositories as repo

router = APIRouter(tags=["admin-org-switch"])


def _org_cookie(value: str) -> dict:
    settings = get_settings()
    return {
        "key": ORG_COOKIE_NAME,
        "value": value,
        "httponly": True,
        "samesite": "lax",
        "secure": settings.is_production,
        # Page-scoped like the admin session: never sent to the app API.
        "path": "/admin",
        "max_age": 12 * 3600,
    }


def _safe_next(raw: str | None) -> str:
    """Only ever redirect back into the admin area (no open redirect)."""
    if not raw or not raw.startswith("/admin") or raw.startswith("//"):
        return "/admin/"
    return raw


@router.post(
    "/admin/switch-org",
    dependencies=[Depends(csrf_origin_check)],
)
def switch_org(
    request: Request,
    org_id: str = Form(default="platform"),
    next: str | None = Form(default=None),
    user=Depends(get_admin_user),
):
    target = (org_id or "platform").strip()
    value = "platform"
    if target != "platform":
        try:
            wanted = uuid.UUID(target)
        except ValueError:
            wanted = None
        if wanted is not None:
            db = SessionLocal()
            try:
                # Membership decides; an unknown or foreign tenant is ignored
                # and the platform view is kept (never a 500).
                if wanted in repo.get_user_organizations(db, user.id):
                    value = str(wanted)
                else:
                    value = "platform"
            finally:
                db.close()

    resp = RedirectResponse(_safe_next(next or request.headers.get("Referer")), 303)
    resp.set_cookie(**_org_cookie(value))
    return resp


@router.get("/admin/switch-org", dependencies=[Depends(get_admin_user)])
def switch_org_form(
    request: Request,
    next: str | None = None,
    user=Depends(get_admin_user),
):
    """The <noscript> fallback: a plain form, no JS required.

    Reads the user from the dependency, not `request.state.admin_user`
    (D-108): this route's only dependency is `get_admin_user`, which validates
    the cookie but never sets that attribute, so the page raised `AttributeError`
    and answered 500 to every request. `admin_scope` tolerates a missing
    attribute; this did not.
    """
    db = SessionLocal()
    try:
        org_ids = repo.get_user_organizations(db, user.id)
    finally:
        db.close()
    from sqlalchemy import select

    from app.db.models.organization import Organization

    db = SessionLocal()
    try:
        orgs = (
            list(
                db.execute(
                    select(Organization)
                    .where(Organization.id.in_(org_ids))
                    .order_by(Organization.name)
                ).scalars()
            )
            if org_ids
            else []
        )
    finally:
        db.close()

    # Escaped explicitly. This is the one admin page built by string
    # concatenation instead of Jinja, and therefore the one page without
    # autoescaping: an organization name is admin-supplied text that reaches
    # every other admin's browser, so interpolating it raw is stored XSS
    # (D-108). Entity-escape all three slots, not just the obvious one.
    forms = "".join(
        f'<li><form method="post" action="/admin/switch-org">'
        f'<input type="hidden" name="org_id" value="{html.escape(str(o.id), quote=True)}">'
        f'<input type="hidden" name="next" value="{html.escape(_safe_next(next), quote=True)}">'
        f'<button>{html.escape(o.name)}</button></form></li>'
        for o in orgs
    )
    body = (
        "<!doctype html><meta charset='utf-8'><title>Switch organization</title>"
        "<h1>Switch organization</h1><ul>"
        '<li><form method="post" action="/admin/switch-org">'
        '<input type="hidden" name="org_id" value="platform">'
        f'<input type="hidden" name="next" value="{html.escape(_safe_next(next), quote=True)}">'
        "<button>Platform view</button></form></li>"
        f"{forms}</ul>"
    )
    from fastapi.responses import HTMLResponse

    return HTMLResponse(body)
