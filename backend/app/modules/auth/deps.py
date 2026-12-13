"""Auth dependencies: current user resolution + RBAC enforcement."""

import uuid
from dataclasses import dataclass

from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.security import decode_token
from app.db.models.user import User
from app.db.session import get_db
from app.modules.auth import repositories as repo

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

PRIVILEGED_ROLES = {
    "platform_super_admin",
    "platform_admin",
    "org_owner",
    "org_admin",
    "teacher",
    "manager",
}


@dataclass
class RequestContext:
    ip: str | None
    request_id: str | None
    user_agent: str | None
    # Active tenant for this request (Phase 18). Carried so service-layer
    # writes can scope their lookups the same way the read paths do; a
    # handler that never resolved a tenant leaves this None = platform.
    organization_id: uuid.UUID | None = None

    @property
    def device_info(self) -> dict:
        return {"user_agent": self.user_agent} if self.user_agent else None


def get_request_context(request: Request) -> RequestContext:
    return RequestContext(
        ip=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
        user_agent=request.headers.get("User-Agent"),
        organization_id=getattr(request.state, "organization_id", None),
    )


# --- tenant context (Phase 17, D-068) ---------------------------------------
#
# The active tenant is resolved per request and cached on `request.state`, so
# a permission check and a handler in the same request can never disagree
# about which tenant they are acting in.

ORG_HEADER = "X-Organization-Id"


def _assert_org_usable(db: Session, org_id: uuid.UUID) -> None:
    """A suspended tenant locks its members out (D-068 §3).

    Checked on every request rather than only at login, so that suspending a
    school ends existing sessions too — otherwise a 12-hour access token
    would keep a suspended tenant running until it expired.
    """
    from app.db.models.organization import Organization

    org = db.execute(
        select(Organization).where(Organization.id == org_id)
    ).scalar_one_or_none()
    if org is None:
        raise AppError(403, "forbidden", "Organization not found")
    if org.status == "suspended":
        raise AppError(403, "org_suspended", "This organization is suspended")


def resolve_organization(request: Request, user: User, db: Session) -> uuid.UUID | None:
    """Tenant for this request: the header when the user belongs to it.

    Absent header + exactly one membership ⇒ that tenant (a single-school
    teacher should not have to send a header). Otherwise the request stays
    platform-scoped, which is the *narrower* view, never the wider one.
    """
    cached = getattr(request.state, "organization_id", None)
    if cached is not None:
        return cached
    # D-140: "which tenants does this account belong to" is an identity read --
    # it comes out of `user_roles`, which is tenant-scoped, and it happens before
    # there is a tenant to bind. Outside the window it answered `[]`, so every
    # member of a school resolved to the platform view and lost every permission
    # their own role grants. The window is closed again before the handler runs;
    # everything below `resolve_organization` still sees the bound tenant.
    from app.db.rls import identity_scope

    with identity_scope(db):
        memberships = repo.get_user_organizations(db, user.id)
    chosen: uuid.UUID | None = None
    raw = request.headers.get(ORG_HEADER)
    if raw:
        try:
            wanted = uuid.UUID(raw)
        except ValueError:
            raise AppError(400, "validation_error", "Invalid organization id") from None
        if wanted not in memberships:
            # Not a member → do not fall back silently, it hides bugs.
            raise AppError(403, "forbidden", "Not a member of this organization")
        chosen = wanted
    elif len(memberships) == 1:
        chosen = memberships[0]
    if chosen is not None:
        _assert_org_usable(db, chosen)
    request.state.organization_id = chosen
    # Defense in depth (Phase 18, D-079): bind the DB transaction to the same
    # tenant the Python code is scoping by. If a query below forgets its
    # filter, Postgres returns nothing instead of another tenant's rows.
    _bind_rls(db, chosen)
    return chosen


def _bind_rls(db: Session, organization_id: uuid.UUID | None) -> None:
    """Best-effort: a database without the RLS migration must still work.

    RLS is the safety net, not the primary mechanism, so a deployment that has
    not run migration 0011 yet keeps behaving exactly as before.
    """
    try:
        from app.db.rls import set_tenant

        set_tenant(db, organization_id)
    except Exception:  # noqa: BLE001 — missing GUC support is not fatal
        db.rollback()


def get_active_organization(request: Request, user: User, db: Session) -> uuid.UUID | None:
    return resolve_organization(request, user, db)


def get_current_user(
    request: Request,
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Validates access token, user status, and live session family."""
    claims = decode_token(token, expected_type="access")
    try:
        user_id = uuid.UUID(claims["sub"])
    except (KeyError, ValueError):
        raise AppError(401, "unauthorized", "Invalid or expired token") from None
    # D-140: this is the other half of identity resolution. The token names a
    # user but says nothing about a tenant, and `resolve_organization` below
    # cannot run until the user row is loaded -- so with the policy narrowed to
    # platform rows, every authenticated request 401'd here even when the login
    # itself had just succeeded. The window closes before the handler runs, so
    # nothing below this dependency is exempt.
    from app.db.rls import identity_scope

    with identity_scope(db):
        user = repo.get_user_by_id(db, user_id)
        if user is None or user.status != "active" or user.deleted_at is not None:
            raise AppError(401, "unauthorized", "Invalid or expired token")
        family_id = claims.get("sid")
        try:
            fam = uuid.UUID(str(family_id))
        except (TypeError, ValueError):
            raise AppError(401, "unauthorized", "Invalid or expired token") from None
        # Immediate revocation: access tokens die with their refresh family.
        if not repo.family_has_active_token(db, fam, user.id):
            raise AppError(401, "unauthorized", "Session revoked")
    # Tenant context for this request (D-068). Resolved once, cached on state.
    resolve_organization(request, user, db)
    return user


def _active_org(request: Request, user: User, db: Session) -> uuid.UUID | None:
    return resolve_organization(request, user, db)


def require_roles(*role_keys: str):
    def _dep(
        request: Request,
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        keys = set(repo.get_user_role_keys(db, user.id, _active_org(request, user, db)))
        if not keys.intersection(role_keys):
            raise AppError(403, "forbidden", "Insufficient permissions")
        return user

    return _dep


def require_privileged():
    def _dep(
        request: Request,
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        keys = set(repo.get_user_role_keys(db, user.id, _active_org(request, user, db)))
        if not keys.intersection(PRIVILEGED_ROLES):
            raise AppError(403, "forbidden", "Insufficient permissions")
        return user

    return _dep


def require_permission(*permission_keys: str):
    def _dep(
        request: Request,
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        perms = set(
            repo.get_user_permission_keys(db, user.id, _active_org(request, user, db))
        )
        if not perms.intersection(permission_keys):
            raise AppError(403, "forbidden", "Insufficient permissions")
        return user

    return _dep


def user_out(db: Session, user: User, organization_id: uuid.UUID | None = None) -> dict:
    return {
        "id": str(user.id),
        "email": user.email,
        "display_name": user.display_name,
        "email_verified": user.email_verified_at is not None,
        "mfa_enabled": bool(user.mfa_enabled),
        "organization_id": str(organization_id) if organization_id else None,
        "roles": sorted(repo.get_user_role_keys(db, user.id, organization_id)),
        "permissions": repo.get_user_permission_keys(db, user.id, organization_id),
    }
