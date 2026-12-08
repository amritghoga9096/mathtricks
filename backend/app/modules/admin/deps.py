"""Admin dependencies: cookie auth, permission gates, CSRF origin check."""

from fastapi import Depends, Request

from app.core.exceptions import AppError
from app.db.models.user import User
from app.db.session import SessionLocal
from app.modules.admin.sessions import ADMIN_COOKIE_NAME, resolve_admin_session
from app.modules.auth import repositories as repo


def _login_redirect() -> AppError:
    # 303 + Location: browsers follow it even though the body is the JSON
    # envelope (HTML pages stay usable without JS).
    return AppError(
        303, "redirect", "Admin login required",
        headers={"Location": "/admin/login"},
    )


def get_admin_user(request: Request) -> User:
    cookie = request.cookies.get(ADMIN_COOKIE_NAME)
    if not cookie:
        raise _login_redirect()
    try:
        return resolve_admin_session(cookie)
    except AppError:
        # Invalid/expired/revoked session → back to the login form.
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
                org_id = repo.get_admin_organization(db, user.id)
            perms = set(repo.get_user_permission_keys(db, user.id, org_id))
            request.state.organization_id = org_id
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
