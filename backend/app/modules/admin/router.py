"""Admin SaaS routes — server-rendered Jinja2 pages under /admin (D-024).

Handlers stay thin: permission dependency + query + template context.
Business writes go through repositories with audit entries.
"""

import json
import logging
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import func, or_, select, true
from sqlalchemy.orm import Session
from starlette.templating import Jinja2Templates

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.ids import uuid7
from app.core.ratelimit import rate_limit_dependency
from app.core.security import (
    create_mfa_pending_token,
    decode_token,
    encrypt_secret,
    hash_password,
    verify_password,
)
from app.db.models.admin import FeatureFlag, IntegrationSecret, SystemSetting
from app.db.models.auth import AuditLog, Permission, Role, RolePermission
from app.db.models.content import ContentNode, Question
from app.db.models.gamification import Badge, UserStreak, XpLedger
from app.db.models.payment import UserEntitlement
from app.db.models.site import BlogPost, ContactMessage, Page
from app.db.models.user import User
from app.db.rls import identity_scope
from app.db.session import SessionLocal, get_db
from app.modules.admin.deps import (
    admin_scope,
    csrf_origin_check,
    get_admin_user,
    get_enrol_user,
    require_admin_permission,
)
from app.modules.admin.scope import visible_user_ids
from app.modules.admin.sessions import (
    ADMIN_COOKIE_NAME,
    issue_admin_enrol_session,
    issue_admin_session,
    revoke_admin_session,
)
from app.modules.audit.service import humanize_action, write_audit
from app.modules.auth import repositories as repo
from app.modules.auth import service as auth_service
from app.modules.auth.deps import PRIVILEGED_ROLES, get_request_context
from app.modules.auth.lockout_notify import queue_lockout_email
from app.modules.site.branding import (
    clear_branding_cache,
    install_branding,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["admin"])

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates" / "admin"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
install_branding(templates)
# Readable audit labels (D-173 follow-up): action keys render as text.
templates.env.filters["audit_text"] = humanize_action

# D-126: `subject_field` is what stops this being a lockout weapon. The admin
# login is a form POST, so the subject is taken from the submitted email rather
# than a JSON body (see `rate_limit_dependency`). Without it, an attacker on a
# shared address spends the budget and the real admin's correct password 429s --
# the exact scenario D-098 fixed for the API and left open here.
admin_login_limiter = rate_limit_dependency(
    "admin_ui_login",
    limit=5,
    window_seconds=60,
    subject_field="email",
    on_account_lockout=queue_lockout_email,  # D-147
)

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
    ("mfa", "/admin/mfa", "Two-factor"),
]


def _page(
    request: Request,
    name: str,
    ctx: dict,
    status: int = 200,
) -> HTMLResponse:
    ctx = {**ctx, **admin_scope(request), "request": request, "nav": NAV, "active": name}
    return templates.TemplateResponse(request, name, ctx, status_code=status)


def _redirect(location: str) -> RedirectResponse:
    return RedirectResponse(location, status_code=303)


def _admin_cookie(value: str) -> dict:
    settings = get_settings()
    return {
        "key": ADMIN_COOKIE_NAME,
        "value": value,
        "httponly": True,
        "samesite": "lax",
        "secure": settings.is_production,
        "path": "/admin",
        "max_age": 12 * 3600,
    }


# --------------------------------------------------------------------------
# Login / logout
# --------------------------------------------------------------------------

@router.get("/admin/login")
def login_form(request: Request):
    cookie = request.cookies.get(ADMIN_COOKIE_NAME)
    if cookie:
        try:
            decode_token(cookie, expected_type="admin_web")
            return _redirect("/admin/")
        except AppError:
            pass
    return _page(request, "login.html", {"error": None, "mfa_required": False})


@router.post("/admin/login")
def login_submit(
    request: Request,
    email: str = Form(...),
    # Optional: the MFA second step posts an empty password (some HTTP
    # clients omit empty form values entirely).
    password: str | None = Form(default=None),
    mfa_token: str | None = Form(None),
    code: str | None = Form(None),
    db: Session = Depends(get_db),
    _limit: None = Depends(admin_login_limiter),
):
    ctx = get_request_context(request)
    password = password or ""
    enrol = False  # set only on the D-144 bootstrap branch below
    try:
        # D-140: this handler is the admin *UI* login, and it is a separate
        # implementation from `auth.service.admin_login` -- so it needs its own
        # pre-auth window. Before a tenant is known the `users`, `user_roles`
        # and `org_members` policies reduce to platform rows, which made a valid
        # org admin answer 401 here while the API login worked. No commit
        # happens inside the scope; the session cookie is issued after it.
        with identity_scope(db):
            if mfa_token:
                claims = decode_token(mfa_token, expected_type="mfa_pending")
                user = repo.get_user_by_id(db, uuid.UUID(claims["sub"]))
                if user is None or user.status != "active":
                    raise AppError(401, "unauthorized", "Invalid email or password")
                if not set(repo.get_admin_role_keys(db, user.id)).intersection(
                    PRIVILEGED_ROLES
                ):
                    raise AppError(403, "forbidden", "Not an admin account")
                from app.modules.admin.sessions import verify_mfa_and_issue

                cookie_value, family_id = verify_mfa_and_issue(db, user, code or "")
            else:
                user = repo.get_user_by_email(db, email)
                if user is None:
                    _dummy = hash_password("timing-equalizer-dummy-pw")
                    verify_password(_dummy, password)
                    raise AppError(401, "unauthorized", "Invalid email or password")
                if not verify_password(user.password_hash or "", password):
                    raise AppError(401, "unauthorized", "Invalid email or password")
                if user.status != "active" or user.deleted_at is not None:
                    raise AppError(403, "account_disabled", "This account is not active")
                if not set(repo.get_admin_role_keys(db, user.id)).intersection(
                    PRIVILEGED_ROLES
                ):
                    raise AppError(403, "forbidden", "Not an admin account")
                # D-141: this branch used to be `if user.mfa_enabled:` alone, so
                # an admin who had not enrolled went straight through to a
                # cookie. `require_admin_mfa` was then enforced by the API login
                # (`auth.service.admin_login`) and by nothing else -- toggling
                # the setting closed the API door and left this one open, which
                # is the check being config-dependent inside a single surface.
                if user.mfa_enabled:
                    # Second step of a normal sign-in: the account has a
                    # factor, so challenge it. Keyed on enrollment rather than
                    # on the setting, because a pending token for an account
                    # with no secret is a code box that can never succeed.
                    return _page(
                        request,
                        "login.html",
                        {
                            "error": None,
                            "mfa_required": True,
                            "mfa_token": create_mfa_pending_token(str(user.id)),
                            "email": email,
                        },
                        status=200,
                    )
                enrol = False
                if get_settings().require_admin_mfa:
                    # D-144: the password is proved and the factor does not
                    # exist yet. D-141 keeps the *full* session refused -- but
                    # a correct password has to reach `/admin/mfa`, or a fresh
                    # install with the setting on can never enrol anyone and
                    # the control is a deadlock rather than a control. This
                    # pass satisfies `get_enrol_user` and nothing else: every
                    # other admin page decodes `admin_web` only, and the pass
                    # dies the moment the account enrolls.
                    cookie_value, family_id = issue_admin_enrol_session(user)
                    enrol = True
                else:
                    cookie_value, family_id = issue_admin_session(user)

        write_audit(
            action="admin_ui_enrol_login" if enrol else "admin_ui_login",
            actor_user_id=str(user.id),
            actor_ip=ctx.ip,
            request_id=ctx.request_id,
            after={"scope": "enrol"} if enrol else None,
        )
        resp = _redirect("/admin/mfa" if enrol else "/admin/")
        resp.set_cookie(**_admin_cookie(cookie_value))
        return resp
    except AppError as exc:
        return _page(
            request,
            "login.html",
            {"error": exc.message, "mfa_required": False},
            status=exc.status_code,
        )


@router.post("/admin/logout")
def logout(request: Request):
    cookie = request.cookies.get(ADMIN_COOKIE_NAME)
    if cookie:
        try:
            claims = decode_token(cookie, expected_type="admin_web")
            revoke_admin_session(str(claims.get("sid", "")))
        except AppError:
            pass
        write_audit(action="admin_ui_logout", request_id=getattr(request.state, "request_id", None))
    resp = _redirect("/admin/login")
    resp.delete_cookie(ADMIN_COOKIE_NAME, path="/admin")
    return resp


# --------------------------------------------------------------------------
# Own MFA enrolment (D-141 / D-142)
# --------------------------------------------------------------------------

# Service responses with a JSON body (setup, enable) and dicts; the page only
# needs the fields it shows, so it reads them defensively rather than binding to
# the API shape.
MFA_TEMPLATE = "mfa.html"


@router.get("/admin/mfa")
def mfa_page(request: Request, user: User = Depends(get_enrol_user)):
    """Enrol *this* account's second factor.

    The API has had `/admin/mfa/{setup,enable,disable}` since Phase 4 and the UI
    has never exposed them. That made the deployment item "require MFA for admins"
    impossible to carry out from the product: an operator could turn the setting
    on, but every admin would then be locked out with no page to enrol on --
    which is exactly what D-141's new refusal message tells them to go and find.
    """
    return _page(
        request,
        MFA_TEMPLATE,
        {
            "error": None,
            "secret": None,
            "provisioning_uri": None,
            "enabled": bool(user.mfa_enabled),
            "pending": user.mfa_secret_ciphertext is not None and not user.mfa_enabled,
            "required": get_settings().require_admin_mfa,
        },
    )


@router.post("/admin/mfa/setup", dependencies=[Depends(csrf_origin_check)])
def mfa_page_setup(request: Request, user: User = Depends(get_enrol_user)):
    """Mint a pending secret and show it once, with the otpauth URI."""
    db = SessionLocal()
    try:
        # The session user came from another Session; reload it here so the
        # write lands on a row this session owns.
        fresh = repo.get_user_by_id(db, user.id)
        if fresh is None:
            raise AppError(401, "unauthorized", "Session no longer valid")
        details = auth_service.mfa_setup(db, fresh, _ctx(request))
    except AppError as exc:
        db.rollback()
        return _page(
            request,
            MFA_TEMPLATE,
            {
                "error": exc.message,
                "secret": None,
                "provisioning_uri": None,
                "enabled": bool(user.mfa_enabled),
                "pending": True,
                "required": get_settings().require_admin_mfa,
            },
            status=exc.status_code,
        )
    finally:
        db.close()
    return _page(
        request,
        MFA_TEMPLATE,
        {
            "error": None,
            "secret": details["secret"],
            "provisioning_uri": details["provisioning_uri"],
            "enabled": False,
            "pending": True,
            "required": get_settings().require_admin_mfa,
        },
    )


def _mfa_render(request: Request, user: User, error: str | None, status: int):
    """Re-render after a failed code, without stranding the user.

    A pending secret survives a wrong code (it is only cleared by `disable`), so
    reporting "Not enabled" would send them back to a page that implies nothing
    is in progress and offers to start over -- when the half-done attempt is
    exactly what they need to finish. `pending` lets the template say so.
    """
    pending = user.mfa_secret_ciphertext is not None and not user.mfa_enabled
    return _page(
        request,
        MFA_TEMPLATE,
        {
            "error": error,
            "secret": None,
            "provisioning_uri": None,
            "enabled": bool(user.mfa_enabled),
            "pending": pending,
            "required": get_settings().require_admin_mfa,
        },
        status=status,
    )


@router.post("/admin/mfa/enable", dependencies=[Depends(csrf_origin_check)])
def mfa_page_enable(
    request: Request,
    code: str = Form(default=""),
    user: User = Depends(get_enrol_user),
):
    db = SessionLocal()
    try:
        fresh = repo.get_user_by_id(db, user.id)
        if fresh is None:
            raise AppError(401, "unauthorized", "Session no longer valid")
        auth_service.mfa_enable(db, fresh, (code or "").strip(), _ctx(request))
    except AppError as exc:
        db.rollback()
        # The pending secret survives a wrong code (it is only cleared on
        # disable), so the page can just ask again.
        return _mfa_render(request, user, exc.message, 400)
    finally:
        db.close()
    return _redirect("/admin/mfa")


@router.post("/admin/mfa/disable", dependencies=[Depends(csrf_origin_check)])
def mfa_page_disable(
    request: Request,
    code: str = Form(default=""),
    user: User = Depends(get_enrol_user),
):
    db = SessionLocal()
    try:
        fresh = repo.get_user_by_id(db, user.id)
        if fresh is None:
            raise AppError(401, "unauthorized", "Session no longer valid")
        auth_service.mfa_disable(db, fresh, (code or "").strip(), _ctx(request))
    except AppError as exc:
        db.rollback()
        return _mfa_render(request, user, exc.message, 400)
    finally:
        db.close()
    return _redirect("/admin/mfa")


def _ctx(request: Request):
    from app.modules.auth.deps import get_request_context

    return get_request_context(request)


# --------------------------------------------------------------------------
# Dashboard
# --------------------------------------------------------------------------

# Every admin role holds `users.view` (0002 seed), so this is the permission
# that means "may land on the admin home". `get_admin_user` alone was wrong
# for a different reason: it never sets `request.state.admin_user`, and
# `admin_scope` bails out without that attribute — so the tenant switcher
# silently vanished from the one page everyone starts on (D-108).
def _scoped(column, visible: set | None):
    """`WHERE TRUE` when the caller sees everything, else the id set.

    Written as a helper rather than an `if` at each count so the "None means no
    filter" convention is in exactly one place.
    """
    if visible is None:
        return true()
    return column.in_(visible)


@router.get("/admin/", dependencies=[Depends(require_admin_permission("users.view"))])
def dashboard(request: Request):
    db = SessionLocal()
    try:
        # D-135: `users.view` is a tenant permission; every count and panel here
        # was product-wide.
        visible = visible_user_ids(db, getattr(request.state, "organization_id", None))
        counts = {
            "users_total": db.execute(
                select(func.count(User.id)).where(_scoped(User.id, visible))
            ).scalar()
            or 0,
            "users_active": db.execute(
                select(func.count(User.id)).where(
                    User.status == "active", _scoped(User.id, visible)
                )
            ).scalar()
            or 0,
            "users_suspended": db.execute(
                select(func.count(User.id)).where(
                    User.status == "suspended", _scoped(User.id, visible)
                )
            ).scalar()
            or 0,
            "flags_enabled": db.execute(
                select(func.count(FeatureFlag.id)).where(FeatureFlag.enabled.is_(True))
            ).scalar()
            or 0,
            "flags_total": db.execute(select(func.count(FeatureFlag.id))).scalar() or 0,
            "secrets_configured": db.execute(
                select(func.count(IntegrationSecret.id)).where(
                    IntegrationSecret.status == "configured"
                )
            ).scalar()
            or 0,
            "messages_new": db.execute(
                select(func.count(ContactMessage.id)).where(
                    ContactMessage.status == "new"
                )
            ).scalar()
            or 0,
            "questions_published": db.execute(
                select(func.count(Question.id)).where(
                    Question.status == "published"
                )
            ).scalar()
            or 0,
        }
        # D-167: chart data for the dashboard. Bucketing happens in Python on
        # purpose — `date_trunc` is dialect-specific and these volumes are
        # dashboard-sized, not warehouse-sized.
        start = (
            datetime.now(timezone.utc) - timedelta(days=13)
        ).replace(hour=0, minute=0, second=0, microsecond=0)
        labels = [
            (start + timedelta(days=i)).strftime("%m-%d") for i in range(14)
        ]

        def _day_key(ts: datetime) -> str:
            if ts.tzinfo is None:  # sqlite test rows come back naive (UTC)
                ts = ts.replace(tzinfo=timezone.utc)
            return ts.astimezone(timezone.utc).strftime("%m-%d")

        def _count_series(timestamps) -> list[int]:
            totals = dict.fromkeys(labels, 0)
            for ts in timestamps:
                key = _day_key(ts)
                if key in totals:
                    totals[key] += 1
            return [totals[label] for label in labels]

        def _sum_series(pairs) -> list[int]:
            totals = dict.fromkeys(labels, 0)
            for ts, value in pairs:
                key = _day_key(ts)
                if key in totals:
                    totals[key] += int(value)
            return [totals[label] for label in labels]

        signups = _count_series(
            db.execute(
                select(User.created_at).where(
                    User.created_at >= start, _scoped(User.id, visible)
                )
            ).scalars()
        )
        # Audit is the platform's own trail (admin actions), not tenant data —
        # it stays unscoped exactly like `recent_audit` above.
        audit_events = _count_series(
            db.execute(
                select(AuditLog.created_at).where(AuditLog.created_at >= start)
            ).scalars()
        )
        xp_earned = _sum_series(
            db.execute(
                select(XpLedger.created_at, XpLedger.delta).where(
                    XpLedger.created_at >= start,
                    _scoped(XpLedger.user_id, visible),
                )
            ).all()
        )
        mix_rows = db.execute(
            select(AuditLog.action, func.count())
            .where(AuditLog.created_at >= start)
            .group_by(AuditLog.action)
            .order_by(func.count().desc())
            .limit(6)
        ).all()
        inventory = [
            ("Questions", db.execute(
                select(func.count(Question.id)).where(
                    Question.status == "published"
                )
            ).scalar() or 0),
            ("Topics", db.execute(
                select(func.count(ContentNode.id)).where(
                    ContentNode.status == "published",
                    ContentNode.deleted_at.is_(None),
                )
            ).scalar() or 0),
            ("Pages", db.execute(
                select(func.count(Page.id)).where(Page.status == "published")
            ).scalar() or 0),
            ("Posts", db.execute(
                select(func.count(BlogPost.id)).where(
                    BlogPost.status == "published"
                )
            ).scalar() or 0),
            ("Badges", db.execute(
                select(func.count(Badge.id)).where(Badge.status == "published")
            ).scalar() or 0),
        ]
        chart = {
            "activity": {
                "labels": labels,
                "signups": signups,
                "audit": audit_events,
                "xp": xp_earned,
            },
            "auditMix": {
                "labels": [row[0] for row in mix_rows],
                "values": [row[1] for row in mix_rows],
            },
            "inventory": {
                "labels": [row[0] for row in inventory],
                "values": [row[1] for row in inventory],
            },
        }
        # D-135: `users.view` is held by org_admin and teacher too, so this
        # panel listed every account in the product to every school.
        recent_stmt = select(User)
        if visible is not None:
            recent_stmt = recent_stmt.where(User.id.in_(visible))
        recent_users = db.execute(
            recent_stmt.order_by(User.created_at.desc()).limit(8)
        ).scalars().all()
        recent_audit = db.execute(
            select(AuditLog).order_by(AuditLog.created_at.desc()).limit(8)
        ).scalars().all()
        return _page(
            request,
            "dashboard.html",
            {
                "counts": counts,
                "recent_users": recent_users,
                "recent_audit": recent_audit,
                "chart": chart,
            },
        )
    finally:
        db.close()


# --------------------------------------------------------------------------
# Users
# --------------------------------------------------------------------------

@router.get("/admin/users", dependencies=[Depends(require_admin_permission("users.view"))])
def users_list(
    request: Request,
    q: str | None = None,
    status: str | None = None,
    offset: int = 0,
):
    db = SessionLocal()
    try:
        # D-135: the permission is `users.view`, which tenant roles hold; the
        # query had no tenant at all, so it listed every account in the product
        # and the search box could confirm whether any email exists.
        visible = visible_user_ids(db, getattr(request.state, "organization_id", None))
        stmt = select(User)
        if visible is not None:
            stmt = stmt.where(User.id.in_(visible))
        if q:
            stmt = stmt.where(
                or_(User.email.ilike(f"%{q}%"), User.display_name.ilike(f"%{q}%"))
            )
        if status in ("active", "suspended"):
            stmt = stmt.where(User.status == status)
        total = db.execute(
            select(func.count()).select_from(stmt.subquery())
        ).scalar() or 0
        users = db.execute(
            stmt.order_by(User.created_at.desc()).offset(max(offset, 0)).limit(50)
        ).scalars().all()
        return _page(
            request,
            "users_list.html",
            {"users": users, "q": q or "", "status": status or "",
             "offset": offset, "total": total},
        )
    finally:
        db.close()


@router.get(
    "/admin/users/{user_id}",
    dependencies=[Depends(require_admin_permission("users.view"))],
)
def user_detail(request: Request, user_id: str):
    db = SessionLocal()
    try:
        try:
            uid = uuid.UUID(user_id)
        except ValueError:
            raise AppError(404, "not_found", "User not found") from None
        # D-135: same rule as the list, and 404 rather than 403 so the page is
        # not an "does this account exist" oracle.
        visible = visible_user_ids(db, getattr(request.state, "organization_id", None))
        user = repo.get_user_by_id(db, uid)
        if user is None or (visible is not None and uid not in visible):
            raise AppError(404, "not_found", "User not found")
        roles = repo.get_user_role_keys(db, uid)
        permissions = repo.get_user_permission_keys(db, uid)
        from app.modules.auth.repositories import list_sessions

        sessions = [s for s in list_sessions(db, uid) if s["active"]]
        audit_rows = db.execute(
            select(AuditLog)
            .where(AuditLog.actor_user_id == str(uid))
            .order_by(AuditLog.created_at.desc())
            .limit(15)
        ).scalars().all()
        # D-168: engagement at a glance — admins manage retention from here.
        xp_total = (
            db.execute(
                select(func.coalesce(func.sum(XpLedger.delta), 0)).where(
                    XpLedger.user_id == uid
                )
            ).scalar()
            or 0
        )
        streak = db.execute(
            select(UserStreak).where(UserStreak.user_id == uid)
        ).scalar_one_or_none()
        premium_until = None
        for ent in db.execute(
            select(UserEntitlement)
            .where(UserEntitlement.user_id == uid, UserEntitlement.status == "paid")
            .order_by(UserEntitlement.created_at.desc())
            .limit(5)
        ).scalars().all():
            if ent.expires_at is None or ent.expires_at > datetime.now(timezone.utc):
                premium_until = ent.expires_at
                break
        return _page(
            request,
            "user_detail.html",
            {"u": user, "roles": roles, "permissions": permissions,
             "active_sessions": len(sessions), "audit_rows": audit_rows,
             "xp_total": int(xp_total), "streak": streak,
             "premium_until": premium_until},
        )
    finally:
        db.close()


@router.post(
    "/admin/users/{user_id}/suspend",
    dependencies=[Depends(require_admin_permission("users.manage")), Depends(csrf_origin_check)],
)
def user_suspend(request: Request, user_id: str, admin=Depends(get_admin_user)):
    ctx = get_request_context(request)
    db = SessionLocal()
    try:
        uid = uuid.UUID(user_id)
        # D-135: `users.manage` is held by `org_owner`, so a school owner could
        # suspend any account in the product -- and suspending revokes every
        # session, so it is a full denial of service against another tenant.
        visible = visible_user_ids(db, getattr(request.state, "organization_id", None))
        user = repo.get_user_by_id(db, uid)
        if user is None or (visible is not None and uid not in visible):
            raise AppError(404, "not_found", "User not found")
        user.status = "suspended"
        repo.revoke_all_for_user(db, uid)
        db.commit()
    finally:
        db.close()
    write_audit(
        action="admin_user_suspended",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="user",
        entity_id=user_id,
    )
    return _redirect(f"/admin/users/{user_id}")


@router.post(
    "/admin/users/{user_id}/reactivate",
    dependencies=[Depends(require_admin_permission("users.manage")), Depends(csrf_origin_check)],
)
def user_reactivate(request: Request, user_id: str, admin=Depends(get_admin_user)):
    ctx = get_request_context(request)
    db = SessionLocal()
    try:
        uid = uuid.UUID(user_id)
        visible = visible_user_ids(db, getattr(request.state, "organization_id", None))
        user = repo.get_user_by_id(db, uid)
        if user is None or (visible is not None and uid not in visible):
            raise AppError(404, "not_found", "User not found")
        user.status = "active"
        db.commit()
    finally:
        db.close()
    write_audit(
        action="admin_user_reactivated",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="user",
        entity_id=user_id,
    )
    return _redirect(f"/admin/users/{user_id}")


# --------------------------------------------------------------------------
# Roles matrix
# --------------------------------------------------------------------------

@router.get("/admin/roles", dependencies=[Depends(require_admin_permission("settings.manage"))])
def roles_page(request: Request, error: str | None = None):
    db = SessionLocal()
    try:
        roles = db.execute(select(Role).order_by(Role.key)).scalars().all()
        all_perms = db.execute(select(Permission).order_by(Permission.key)).scalars().all()
        mapping: dict[str, set[str]] = {
            role.id: _role_perms(db, role.id) for role in roles
        }
        return _page(
            request,
            "roles.html",
            {"roles": roles, "permissions": all_perms, "mapping": mapping, "error": error},
        )
    finally:
        db.close()


def _role_perms(db: Session, role_id) -> set[str]:
    rows = db.execute(
        select(Permission.key)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .where(RolePermission.role_id == role_id)
    ).all()
    return {r[0] for r in rows}


@router.post(
    "/admin/roles/{role_id}/permissions",
    dependencies=[
        Depends(require_admin_permission("settings.manage")),
        Depends(csrf_origin_check),
    ],
)
def role_update_permissions(
    request: Request,
    role_id: str,
    permissions: list[str] = Form(default=[]),
    admin=Depends(get_admin_user),
):
    ctx = get_request_context(request)
    db = SessionLocal()
    try:
        try:
            rid = uuid.UUID(role_id)
        except ValueError:
            raise AppError(404, "not_found", "Role not found") from None
        role = db.execute(select(Role).where(Role.id == rid)).scalar_one_or_none()
        if role is None:
            raise AppError(404, "not_found", "Role not found")
        wanted = set(permissions)
        valid_ids = {
            p.id: p.key for p in db.execute(select(Permission)).scalars().all()
        }
        # replace full set for this role
        from sqlalchemy import delete

        db.execute(delete(RolePermission).where(RolePermission.role_id == rid))
        for pid, pkey in valid_ids.items():
            if pkey in wanted:
                db.add(RolePermission(role_id=rid, permission_id=pid))
        db.commit()
    finally:
        db.close()
    write_audit(
        action="admin_role_permissions_updated",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="role",
        entity_id=role_id,
        after={"permissions": sorted(wanted)},
    )
    return _redirect("/admin/roles")


# --------------------------------------------------------------------------
# Audit log
# --------------------------------------------------------------------------

@router.get("/admin/audit", dependencies=[Depends(require_admin_permission("audit.view"))])
def audit_page(request: Request, action: str | None = None, offset: int = 0):
    db = SessionLocal()
    try:
        stmt = select(AuditLog)
        if action:
            stmt = stmt.where(AuditLog.action == action)
        total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar() or 0
        rows = db.execute(
            stmt.order_by(AuditLog.created_at.desc()).offset(max(offset, 0)).limit(50)
        ).scalars().all()
        actions = [
            r[0]
            for r in db.execute(
                select(AuditLog.action).distinct().order_by(AuditLog.action)
            ).all()
        ]
        return _page(
            request,
            "audit.html",
            {"rows": rows, "actions": actions, "action": action or "",
             "offset": offset, "total": total},
        )
    finally:
        db.close()


# --------------------------------------------------------------------------
# Settings
# --------------------------------------------------------------------------

@router.get("/admin/settings", dependencies=[Depends(require_admin_permission("settings.manage"))])
def settings_page(request: Request, error: str | None = None, saved: str | None = None):
    db = SessionLocal()
    try:
        rows = db.execute(
            select(SystemSetting).order_by(SystemSetting.key)
        ).scalars().all()
        return _page(
            request,
            "settings.html",
            {"rows": rows, "error": error, "saved": saved},
        )
    finally:
        db.close()


@router.post(
    "/admin/settings",
    dependencies=[
        Depends(require_admin_permission("settings.manage")),
        Depends(csrf_origin_check),
    ],
)
def settings_save(
    request: Request,
    key: str = Form(...),
    value: str = Form(...),
    admin=Depends(get_admin_user),
):
    ctx = get_request_context(request)
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return _page(
            request,
            "settings.html",
            {"rows": [], "error": "Value must be valid JSON", "saved": None},
            status=400,
        )
    db = SessionLocal()
    try:
        row = db.execute(
            select(SystemSetting).where(SystemSetting.key == key.strip())
        ).scalar_one_or_none()
        if row is None:
            row = SystemSetting(key=key.strip(), value=parsed)
            db.add(row)
        else:
            row.value = parsed
        row.updated_by = admin.id
        db.commit()
    finally:
        db.close()
    write_audit(
        action="admin_setting_updated",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="system_setting",
        entity_id=key.strip(),
        after={"value": parsed},
    )
    return _redirect(f"/admin/settings?saved={key.strip()}")


# --------------------------------------------------------------------------
# Branding — global name + logo, editable without a deploy (D-173)
# --------------------------------------------------------------------------

_BRANDING_DIR = Path(__file__).resolve().parents[2] / "static" / "branding"
_LOGO_MAX_BYTES = 2_000_000
_LOGO_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
_LOGO_MAGIC = {
    ".png": b"\x89PNG",
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
}


def _store_logo(logo: UploadFile) -> tuple[str | None, str | None]:
    """Persist an uploaded logo under /static/branding; (url, error)."""
    suffix = Path(logo.filename or "").suffix.lower()
    if suffix not in _LOGO_SUFFIXES:
        return None, "Logo must be a PNG, JPG or WEBP file"
    data = logo.file.read(_LOGO_MAX_BYTES + 1)
    if not data:
        return None, "Logo file is empty"
    if len(data) > _LOGO_MAX_BYTES:
        return None, "Logo must be 2 MB or smaller"
    magic = _LOGO_MAGIC.get(suffix)
    if magic is not None:
        if not data.startswith(magic):
            return None, "Logo file does not look like a real image"
    elif not (data[:4] == b"RIFF" and data[8:12] == b"WEBP"):
        return None, "Logo file does not look like a real image"
    _BRANDING_DIR.mkdir(parents=True, exist_ok=True)
    fname = f"brand-{uuid.uuid4().hex[:16]}{suffix}"
    (_BRANDING_DIR / fname).write_bytes(data)
    return f"/static/branding/{fname}", None


def _unlink_branding_file(url: str) -> None:
    """Best-effort cleanup of a replaced logo file."""
    if not url.startswith("/static/branding/"):
        return
    name = url.rsplit("/", 1)[-1]
    if not name or "/" in name or name.startswith("."):
        return
    try:
        (_BRANDING_DIR / name).unlink(missing_ok=True)
    except OSError:
        logger.debug("branding: could not remove %s", name)


@router.post(
    "/admin/branding",
    dependencies=[
        Depends(require_admin_permission("settings.manage")),
        Depends(csrf_origin_check),
    ],
)
async def branding_save(
    request: Request,
    name: str = Form(...),
    logo: UploadFile | None = File(None),
    admin=Depends(get_admin_user),
):
    ctx = get_request_context(request)
    clean = name.strip()
    if not clean or len(clean) > 60:
        return _redirect("/admin/settings?error=" + quote("Name must be 1-60 characters"))
    db = SessionLocal()
    old_logo: str | None = None
    new_logo: str | None = None
    try:
        row = db.execute(
            select(SystemSetting).where(SystemSetting.key == "branding")
        ).scalar_one_or_none()
        if row is not None and isinstance(row.value, dict):
            prev = row.value.get("logo_url")
            old_logo = prev if isinstance(prev, str) else None
        new_logo = old_logo
        if logo is not None and logo.filename:
            stored, error = _store_logo(logo)
            if error is not None:
                return _redirect("/admin/settings?error=" + quote(error))
            new_logo = stored
        payload = {"name": clean, "logo_url": new_logo}
        if row is None:
            db.add(
                SystemSetting(key="branding", value=payload, updated_by=admin.id)
            )
        else:
            row.value = payload
            row.updated_by = admin.id
        db.commit()
        if old_logo and old_logo != new_logo:
            _unlink_branding_file(old_logo)
    finally:
        db.close()
    clear_branding_cache()
    write_audit(
        action="branding_updated",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="system_setting",
        entity_id="branding",
        after={"name": clean, "logo_url": new_logo},
    )
    return _redirect("/admin/settings?saved=branding")


# --------------------------------------------------------------------------
# Secrets vault (write-only — values never rendered)
# --------------------------------------------------------------------------

@router.get("/admin/secrets", dependencies=[Depends(require_admin_permission("secrets.manage"))])
def secrets_page(request: Request, error: str | None = None, saved: str | None = None):
    db = SessionLocal()
    try:
        rows = db.execute(
            select(IntegrationSecret).order_by(IntegrationSecret.key)
        ).scalars().all()
        return _page(
            request,
            "secrets.html",
            {"rows": rows, "error": error, "saved": saved},
        )
    finally:
        db.close()


@router.post(
    "/admin/secrets",
    dependencies=[
        Depends(require_admin_permission("secrets.manage")),
        Depends(csrf_origin_check),
    ],
)
def secrets_write(
    request: Request,
    key: str = Form(...),
    value: str = Form(...),
    admin=Depends(get_admin_user),
):
    from datetime import datetime, timezone

    ctx = get_request_context(request)
    key = key.strip()
    if not key or not value:
        return _page(
            request,
            "secrets.html",
            {"rows": [], "error": "Key and value are required", "saved": None},
            status=400,
        )
    ciphertext, nonce = encrypt_secret(value)
    db = SessionLocal()
    try:
        row = db.execute(
            select(IntegrationSecret).where(IntegrationSecret.key == key)
        ).scalar_one_or_none()
        replacing = row is not None
        if row is None:
            row = IntegrationSecret(id=uuid7(), key=key)
            db.add(row)
        row.ciphertext = ciphertext
        row.nonce = nonce
        row.status = "configured"
        row.rotated_at = datetime.now(timezone.utc)
        row.updated_by = admin.id
        db.commit()
    finally:
        db.close()
    # Audit records ONLY the key + operation — never the value.
    write_audit(
        action="admin_secret_rotated" if replacing else "admin_secret_created",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="integration_secret",
        entity_id=key,
    )
    return _redirect(f"/admin/secrets?saved={key}")


# --------------------------------------------------------------------------
# Feature flags
# --------------------------------------------------------------------------

@router.get("/admin/flags", dependencies=[Depends(require_admin_permission("feature_flags.manage"))])
def flags_page(request: Request, error: str | None = None):
    db = SessionLocal()
    try:
        rows = db.execute(
            select(FeatureFlag).order_by(FeatureFlag.key)
        ).scalars().all()
        return _page(request, "flags.html", {"rows": rows, "error": error})
    finally:
        db.close()


@router.post(
    "/admin/flags/toggle",
    dependencies=[
        Depends(require_admin_permission("feature_flags.manage")),
        Depends(csrf_origin_check),
    ],
)
def flag_toggle(
    request: Request,
    key: str = Form(...),
    admin=Depends(get_admin_user),
):
    ctx = get_request_context(request)
    db = SessionLocal()
    try:
        flag = db.execute(select(FeatureFlag).where(FeatureFlag.key == key)).scalar_one_or_none()
        if flag is None:
            raise AppError(404, "not_found", "Flag not found")
        flag.enabled = not flag.enabled
        flag.updated_by = admin.id
        db.commit()
        new_state = flag.enabled
    finally:
        db.close()
    write_audit(
        action="admin_flag_toggled",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="feature_flag",
        entity_id=key,
        after={"enabled": new_state},
    )
    return _redirect("/admin/flags")


@router.post(
    "/admin/flags/create",
    dependencies=[
        Depends(require_admin_permission("feature_flags.manage")),
        Depends(csrf_origin_check),
    ],
)
def flag_create(
    request: Request,
    key: str = Form(...),
    description: str = Form(""),
    admin=Depends(get_admin_user),
):
    ctx = get_request_context(request)
    key = key.strip()
    if not key:
        return _page(
            request, "flags.html", {"rows": [], "error": "Key is required"}, status=400
        )
    db = SessionLocal()
    try:
        existing = db.execute(
            select(FeatureFlag).where(FeatureFlag.key == key)
        ).scalar_one_or_none()
        if existing is not None:
            db.close()
            return _page(
                request,
                "flags.html",
                {"rows": [], "error": f"Flag '{key}' already exists"},
                status=400,
            )
        db.add(
            FeatureFlag(
                id=uuid7(), key=key, description=description.strip() or None,
                enabled=False, updated_by=admin.id,
            )
        )
        db.commit()
    finally:
        db.close()
    write_audit(
        action="admin_flag_created",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="feature_flag",
        entity_id=key,
    )
    return _redirect("/admin/flags")
