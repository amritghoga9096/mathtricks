"""Admin dependencies: cookie auth, permission gates, CSRF origin check."""

import uuid

from fastapi import Depends, Request
from sqlalchemy import select

from app.core.exceptions import AppError
from app.db.models.user import User
from app.db.session import SessionLocal
from app.modules.admin.sessions import (
    ADMIN_COOKIE_NAME,
    resolve_admin_session,
    resolve_enrol_session,
)
from app.modules.auth import repositories as repo


def _login_redirect() -> AppError:
    # 303 + Location: browsers follow it even though the body is the JSON
    # envelope (HTML pages stay usable without JS).
    return AppError(
        303, "redirect", "Admin login required",
        headers={"Location": "/admin/login"},
    )


def get_admin_user(request: Request) -> User:
    """Full admin session only (typ=admin_web).

    The enrolment pass (D-144) deliberately does *not* satisfy this: it is
    accepted by `get_enrol_user`, which only the enrolment routes use, so
    every other admin page refuses the pass by construction.
    """
    cookie = request.cookies.get(ADMIN_COOKIE_NAME)
    if not cookie:
        raise _login_redirect()
    try:
        return resolve_admin_session(cookie)
    except AppError:
        # Invalid/expired/revoked session → back to the login form.
        raise _login_redirect() from None


def get_enrol_user(request: Request) -> User:
    """Who may see the enrolment page: a full session, or the enrolment pass.

    D-144. With `REQUIRE_ADMIN_MFA` on and the account not enrolled, the login
    has already verified the password and refused a full session; this is the
    one door that pass opens. A full session also qualifies, because an
    enrolled admin reaches the same page to turn the factor off.
    """
    cookie = request.cookies.get(ADMIN_COOKIE_NAME)
    if not cookie:
        raise _login_redirect()
    try:
        try:
            return resolve_admin_session(cookie)
        except AppError:
            return resolve_enrol_session(cookie)
    except AppError:
        raise _login_redirect() from None


def require_admin_permission(*permission_keys: str):
    """Admin gate with tenant scoping (Phase 17, D-068).

    The admin surface is cookie-authenticated, so the tenant comes from the
    same request state the API uses: an org-scoped grant only satisfies a
    page inside that org.
    """

    def _dep(request: Request, user: User = Depends(get_admin_user)) -> User:
        db = SessionLocal()
        try:
            org_id = getattr(request.state, "organization_id", None)
            if org_id is None:
                org_id = resolve_admin_tenant(request, user, db)
            # D-140: bind the same tenant the permission check is about. The
            # admin surface never did, so on the RLS-enforcing role the pages
            # that open their own session (`SessionLocal()`) read as "platform"
            # while this check read as "the tenant" -- the grant was visible to
            # the gate and invisible to the page behind it.
            from app.db.rls import set_tenant

            set_tenant(db, org_id)
            perms = set(repo.get_user_permission_keys(db, user.id, org_id))
            request.state.organization_id = org_id
            request.state.admin_user = user
        finally:
            db.close()
        if not perms.intersection(permission_keys):
            raise AppError(403, "forbidden", "Insufficient permissions")
        return user

    return _dep


def csrf_origin_check(request: Request) -> None:
    """Browsers send Origin on cross-site POSTs — it must match this host.

    Requests without an Origin header (curl, tests, same-origin GET-ish
    clients) pass; modern browsers always attach Origin to POSTs.
    """
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    origin = request.headers.get("Origin")
    if origin is None:
        return
    expected = str(request.base_url).rstrip("/")
    if origin.rstrip("/") != expected:
        raise AppError(403, "forbidden", "Invalid request origin")


# --- tenant switcher (Phase 17 slice 3, D-071) ------------------------------
#
# The chosen tenant lives in a cookie scoped to /admin, so it survives every
# admin page without threading a query parameter through six nav bars. It is
# only a *hint*: `resolve_admin_tenant` re-validates membership on each
# request and falls back to the safe (platform) view otherwise.

ORG_COOKIE_NAME = "admin_org"


def resolve_admin_tenant(request: Request, user: User, db) -> uuid.UUID | None:
    """Tenant for this admin request: explicit choice → membership → platform.

    "Platform view" has to be a *choice*, not a fallback. An org teacher holds
    no platform grants, so defaulting them to it produces a 403 on the very
    pages their role exists for (found by test, D-071). The default is
    therefore the user's first membership in a stable order — always a tenant
    they genuinely belong to, so it can never widen access — and platform only
    when they belong to none, or asked for it explicitly.
    """
    # D-140: identity read -- see the note in `auth.deps.resolve_organization`.
    # Unwrapped, this returned `[]` on the RLS-enforcing role and the admin was
    # scoped to "platform", which is the one tenant they are not a member of.
    from app.db.rls import identity_scope

    with identity_scope(db):
        memberships = sorted(repo.get_user_organizations(db, user.id), key=str)

    raw = request.headers.get("X-Organization-Id") or request.cookies.get(
        ORG_COOKIE_NAME
    )
    if raw:
        if raw == "platform":
            return None
        try:
            wanted = uuid.UUID(raw)
        except ValueError:
            wanted = None  # garbage cookie: ignore it, do not 500 the page
        if wanted is not None:
            # A tenant the user is not in is ignored, never trusted.
            return wanted if wanted in memberships else None
    return memberships[0] if memberships else None


def admin_scope(request: Request) -> dict:
    """Template context for the switcher: which tenant is active, and what else.

    Every admin page already receives `request`; the switcher reads the
    tenant off `request.state` (set by `require_admin_permission`) and asks
    for the membership list once, here, instead of in each router.
    """
    cached = getattr(request.state, "admin_scope_cache", None)
    if cached is not None:
        return cached
    user = getattr(request.state, "admin_user", None)
    if user is None:
        return {"active_org": None, "org_options": []}
    db = SessionLocal()
    try:
        from app.db.models.organization import Organization

        ids = repo.get_user_organizations(db, user.id)
        options = (
            list(
                db.execute(
                    select(Organization)
                    .where(Organization.id.in_(ids))
                    .order_by(Organization.name)
                ).scalars()
            )
            if ids
            else []
        )
        active_id = getattr(request.state, "organization_id", None)
        active = next((o for o in options if o.id == active_id), None)
        scope = {
            "active_org": active,
            "org_options": options,
            "platform_view": active is None,
        }
        request.state.admin_scope_cache = scope
        return scope
    finally:
        db.close()
