"""Admin organization management — /admin/orgs (Phase 17, D-068 §3–4).

`org.manage` (held by `org_owner` and both platform admin roles) plus the
CSRF origin check on every write, and every write is audited. The router is
deliberately thin: lifecycle rules live in `service.py`.
"""

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.templating import Jinja2Templates

from app.core.exceptions import AppError
from app.db.session import SessionLocal
from app.modules.admin.deps import admin_scope, csrf_origin_check, require_admin_permission
from app.modules.admin.scope import visible_org_ids
from app.modules.audit.service import write_audit
from app.modules.auth import repositories as auth_repo
from app.modules.auth.deps import get_request_context
from app.modules.orgs import repositories as repo
from app.modules.orgs import service
from app.modules.orgs.service import ASSIGNABLE_ROLES
from app.modules.site.branding import install_branding

router = APIRouter(tags=["admin-orgs"])

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates" / "admin"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
install_branding(templates)

org_dep = [Depends(require_admin_permission("org.manage"))]
org_post_dep = org_dep + [Depends(csrf_origin_check)]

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
    ctx = {**ctx, **admin_scope(request), "request": request, "nav": NAV, "active": "orgs"}
    return templates.TemplateResponse(request, name, ctx, status_code=status)


def _assert_acting_org(request: Request, oid: uuid.UUID) -> None:
    """Org-scoped staff may only act on their own org (D-107).

    `org_detail` (GET) carried this check since D-080 — with a comment
    explaining that without it the page is an org-enumeration oracle — but the
    *write* routes beside it did not, and `require_admin_permission("org.manage")`
    only asks whether the caller holds that permission **somewhere**. An
    `org_owner` of school A could therefore invite a member into school B:

        POST /admin/orgs/<school B>/invite  ->  303 saved=Invitation+sent

    and the roster row was written. Reading it is a 404, writing it worked.
    The rule is the same on both sides: platform staff (no active tenant) may
    act anywhere; tenant staff may act only inside their own tenant.
    """
    acting_org = getattr(request.state, "organization_id", None)
    if acting_org is not None and acting_org != oid:
        # 404, not 403: never confirm that an id belongs to a real org.
        raise AppError(404, "not_found", "Organization not found")

def _redirect(location: str) -> RedirectResponse:
    return RedirectResponse(location, status_code=303)


def _uid(raw: str, what: str = "Organization") -> uuid.UUID:
    try:
        return uuid.UUID(raw)
    except ValueError:
        raise AppError(404, "not_found", f"{what} not found") from None


@router.get("/admin/orgs", dependencies=org_dep)
def orgs_list(request: Request, error: str | None = None):
    db = SessionLocal()
    try:
        # D-135: `org.manage` is held by `org_owner`, so this listed every
        # school in the product -- name, plan and active member count -- to
        # every school. Tenant staff reach exactly one organization.
        allowed = visible_org_ids(db, getattr(request.state, "organization_id", None))
        orgs = repo.list_organizations(db)
        if allowed is not None:
            orgs = [o for o in orgs if o.id in allowed]
        plans = {p.id: p for p in repo.list_plans(db, active_only=False)}
        rows = [
            {
                "org": org,
                "plan_name": plans[org.plan_id].name if org.plan_id in plans else None,
                "member_count": repo.count_members(db, org.id, status="active"),
            }
            for org in orgs
        ]
        return _page(
            request,
            "orgs_list.html",
            {"rows": rows, "plans": list(plans.values()), "error": error},
        )
    finally:
        db.close()


@router.post("/admin/orgs", dependencies=org_post_dep)
def org_create(
    request: Request,
    name: str = Form(...),
    slug: str = Form(...),
    plan_key: str | None = Form(default=None),
    owner_email: str | None = Form(default=None),
    admin=Depends(require_admin_permission("org.manage")),
):
    # D-135: creating an organization is not "editing my tenant" -- it is
    # adding a tenant. `org.manage` is a tenant permission (org_owner holds it),
    # so without this a school owner could mint new schools on the platform.
    if getattr(request.state, "organization_id", None) is not None:
        raise AppError(403, "forbidden", "Only platform staff can create organizations")
    ctx = get_request_context(request)
    db = SessionLocal()
    try:
        owner_id = None
        email = (owner_email or "").strip()
        if email:
            owner = auth_repo.get_user_by_email(db, email)
            if owner is None:
                raise AppError(
                    400,
                    "validation_error",
                    "No account with that email yet — create the user first",
                )
            owner_id = owner.id
        org = service.create_organization(
            db,
            name=name,
            slug=slug,
            plan_key=(plan_key or "").strip() or None,
            owner_user_id=owner_id,
        )
        db.commit()
        org_id = str(org.id)
        org_slug = org.slug
    except AppError as exc:
        db.rollback()
        orgs = repo.list_organizations(db)
        plans = {p.id: p for p in repo.list_plans(db, active_only=False)}
        rows = [
            {
                "org": o,
                "plan_name": plans[o.plan_id].name if o.plan_id in plans else None,
                "member_count": repo.count_members(db, o.id, status="active"),
            }
            for o in orgs
        ]
        return _page(
            request,
            "orgs_list.html",
            {"rows": rows, "plans": list(plans.values()), "error": exc.message},
            status=exc.status_code,
        )
    finally:
        db.close()

    write_audit(
        action="admin_org_created",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="organization",
        entity_id=org_id,
        after={"slug": org_slug},
    )
    return _redirect(f"/admin/orgs/{org_id}")


@router.get("/admin/orgs/{org_id}", dependencies=org_dep)
def org_detail(
    request: Request,
    org_id: str,
    error: str | None = None,
    saved: str | None = None,
):
    oid = _uid(org_id)
    _assert_acting_org(request, oid)
    db = SessionLocal()
    try:
        # Tenant staff may only open their own org; platform staff (no org
        # state) may open any. Otherwise this page is an org-enumeration
        # oracle that leaks other schools' names and member lists (D-080).
        acting_org = getattr(request.state, "organization_id", None)
        org = None if (acting_org and acting_org != oid) else repo.get_organization(db, oid)
        if org is None:
            raise AppError(404, "not_found", "Organization not found")
        members = [
            {"member": m, "user": u} for m, u in repo.list_members(db, oid)
        ]
        return _page(
            request,
            "org_detail.html",
            {
                "org": org,
                "members": members,
                "plans": repo.list_plans(db, active_only=False),
                "assignable_roles": ASSIGNABLE_ROLES,
                "error": error,
                "saved": saved,
            },
        )
    finally:
        db.close()


@router.post("/admin/orgs/{org_id}/status", dependencies=org_post_dep)
def org_status(
    request: Request,
    org_id: str,
    status: str = Form(...),
    admin=Depends(require_admin_permission("org.manage")),
):
    ctx = get_request_context(request)
    oid = _uid(org_id)
    _assert_acting_org(request, oid)
    db = SessionLocal()
    try:
        service.set_status(db, org_id=oid, status=status)
        db.commit()
    except AppError as exc:
        db.rollback()
        return _redirect(f"/admin/orgs/{org_id}?error={exc.message}")
    finally:
        db.close()
    write_audit(
        action="admin_org_status_changed",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="organization",
        entity_id=org_id,
        after={"status": status},
    )
    return _redirect(f"/admin/orgs/{org_id}?saved=Status+updated")


@router.post("/admin/orgs/{org_id}/plan", dependencies=org_post_dep)
def org_plan(
    request: Request,
    org_id: str,
    plan_key: str | None = Form(default=None),
    admin=Depends(require_admin_permission("org.manage")),
):
    ctx = get_request_context(request)
    oid = _uid(org_id)
    _assert_acting_org(request, oid)
    db = SessionLocal()
    try:
        service.set_plan(db, org_id=oid, plan_key=(plan_key or "").strip() or None)
        db.commit()
    except AppError as exc:
        db.rollback()
        return _redirect(f"/admin/orgs/{org_id}?error={exc.message}")
    finally:
        db.close()
    write_audit(
        action="admin_org_plan_changed",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="organization",
        entity_id=org_id,
        after={"plan": plan_key or None},
    )
    return _redirect(f"/admin/orgs/{org_id}?saved=Plan+updated")


@router.post("/admin/orgs/{org_id}/invite", dependencies=org_post_dep)
def org_invite(
    request: Request,
    org_id: str,
    email: str = Form(...),
    role_key: str = Form(...),
    admin=Depends(require_admin_permission("org.manage")),
):
    """Invite by email — roster + token + queued mail in one transaction."""
    ctx = get_request_context(request)
    oid = _uid(org_id)
    _assert_acting_org(request, oid)
    db = SessionLocal()
    try:
        service.invite_member(
            db, org_id=oid, email=email, role_key=role_key, invited_by=admin.id
        )
        db.commit()
        target = email.strip().lower()
    except AppError as exc:
        db.rollback()
        return _redirect(f"/admin/orgs/{org_id}?error={exc.message}")
    finally:
        db.close()
    write_audit(
        action="admin_org_invite_sent",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="organization",
        entity_id=org_id,
        after={"email": target, "role": role_key},
    )
    return _redirect(f"/admin/orgs/{org_id}?saved=Invitation+sent")


@router.post("/admin/orgs/{org_id}/members", dependencies=org_post_dep)
def org_add_member(
    request: Request,
    org_id: str,
    email: str = Form(...),
    role_key: str = Form(...),
    admin=Depends(require_admin_permission("org.manage")),
):
    ctx = get_request_context(request)
    oid = _uid(org_id)
    _assert_acting_org(request, oid)
    db = SessionLocal()
    try:
        user = auth_repo.get_user_by_email(db, email.strip())
        if user is None:
            raise AppError(
                400,
                "validation_error",
                "No account with that email yet",
            )
        service.add_member(
            db,
            org_id=oid,
            user_id=user.id,
            role_key=role_key,
            invited_by=admin.id,
            status="active",
        )
        db.commit()
        user_id, user_email = str(user.id), user.email
    except AppError as exc:
        db.rollback()
        return _redirect(f"/admin/orgs/{org_id}?error={exc.message}")
    finally:
        db.close()
    write_audit(
        action="admin_org_member_added",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="organization",
        entity_id=org_id,
        after={"user": user_id, "email": user_email, "role": role_key},
    )
    return _redirect(f"/admin/orgs/{org_id}?saved=Member+added")


@router.post("/admin/orgs/{org_id}/members/{user_id}/role", dependencies=org_post_dep)
def org_member_role(
    request: Request,
    org_id: str,
    user_id: str,
    role_key: str = Form(...),
    admin=Depends(require_admin_permission("org.manage")),
):
    ctx = get_request_context(request)
    oid = _uid(org_id)
    _assert_acting_org(request, oid)
    uid = _uid(user_id, "Member")
    db = SessionLocal()
    try:
        service.change_role(db, org_id=oid, user_id=uid, role_key=role_key)
        db.commit()
    except AppError as exc:
        db.rollback()
        return _redirect(f"/admin/orgs/{org_id}?error={exc.message}")
    finally:
        db.close()
    write_audit(
        action="admin_org_member_role_changed",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="organization",
        entity_id=org_id,
        after={"user": user_id, "role": role_key},
    )
    return _redirect(f"/admin/orgs/{org_id}?saved=Role+updated")


@router.post(
    "/admin/orgs/{org_id}/members/{user_id}/remove", dependencies=org_post_dep
)
def org_remove_member(
    request: Request,
    org_id: str,
    user_id: str,
    admin=Depends(require_admin_permission("org.manage")),
):
    ctx = get_request_context(request)
    oid = _uid(org_id)
    _assert_acting_org(request, oid)
    uid = _uid(user_id, "Member")
    db = SessionLocal()
    try:
        service.remove_member(db, org_id=oid, user_id=uid)
        db.commit()
    except AppError as exc:
        db.rollback()
        return _redirect(f"/admin/orgs/{org_id}?error={exc.message}")
    finally:
        db.close()
    write_audit(
        action="admin_org_member_removed",
        actor_user_id=str(admin.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="organization",
        entity_id=org_id,
        after={"user": user_id},
    )
    return _redirect(f"/admin/orgs/{org_id}?saved=Member+removed")
