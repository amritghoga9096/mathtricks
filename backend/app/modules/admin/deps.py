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
    def _dep(user: User = Depends(get_admin_user)) -> User:
        db = SessionLocal()
        try:
            perms = set(repo.get_user_permission_keys(db, user.id))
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
