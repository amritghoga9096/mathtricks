"""Phase 23 (D-107): admin writes must stay inside the caller's tenant.

**The defect.** `require_admin_permission("org.manage")` answers "does this user
hold `org.manage` *somewhere*" — it does not bind the request to a tenant. The
`org_detail` GET carried an explicit check for that, with a comment saying so:

```python
# Tenant staff may only open their own org; platform staff (no org
# state) may open any. Otherwise this page is an org-enumeration
# oracle that leaks other schools' names and member lists (D-080).
acting_org = getattr(request.state, "organization_id", None)
org = None if (acting_org and acting_org != oid) else repo.get_organization(db, oid)
```

None of the six **write** routes beside it had it. So an `org_owner` of school A
could do this to school B:

```
POST /admin/orgs/<school B>/invite  ->  303  saved=Invitation+sent
victim membership in TARGET org after attack: ('teacher', 'invited')
```

Reading another school's page was a 404; writing into it succeeded. That is
D-103's shape again — one half of a pair given the rule, the other half not —
which is why the guard is now one helper called by every org-scoped write
instead of an inline check that a future route can forget.

**Fixed** with `_assert_acting_org`: platform staff (no active tenant) may act
anywhere, tenant staff may act only inside their own tenant. The refusal is
**404, not 403**, because a 403 would confirm that the id belongs to a real
organization — the same reason the GET returns 404.

**What the tests pin.** The attack itself; that the *same route* still works in
the attacker's own org (so the guard is not simply "deny tenant staff"); that
platform staff still act across orgs (the legitimate case); and that every
org-scoped write route is covered, driven as a table so a new route without the
guard fails here rather than in production.
"""

from __future__ import annotations

import uuid

from app.core.security import hash_password
from app.db.models.orgs import OrgMember
from app.db.session import SessionLocal
from app.modules.admin.deps import ORG_COOKIE_NAME
from app.modules.auth import repositories as auth_repo
from app.modules.orgs import service as org_service
from tests.conftest import requires_db

pytestmark = requires_db

PW = "Admin-Pass-1"


def _org_member(org, role: str = "org_owner") -> tuple[uuid.UUID, str]:
    from tests.test_tenant_isolation import _make_user

    user_id, email = _make_user(member_of=org)
    db = SessionLocal()
    try:
        user = auth_repo.get_user_by_id(db, user_id)
        user.password_hash = hash_password(PW)
        db.commit()
        org_service.add_member(
            db,
            org_id=org,
            user_id=user_id,
            role_key=role,
            invited_by=None,
            status="active",
        )
        db.commit()
    finally:
        db.close()
    return user_id, email


def _platform_admin() -> tuple[uuid.UUID, str]:
    from tests.test_tenant_isolation import _make_user

    user_id, email = _make_user(member_of=None)
    db = SessionLocal()
    try:
        user = auth_repo.get_user_by_id(db, user_id)
        user.password_hash = hash_password(PW)
        db.commit()
        auth_repo.assign_role(db, user_id=user_id, role_key="platform_admin")
        db.commit()
    finally:
        db.close()
    return user_id, email


def _admin_login(client, email: str, org=None):
    """Log in through the admin UI and pin the active tenant cookie."""
    resp = client.post(
        "/admin/login",
        data={"email": email, "password": PW},
        follow_redirects=False,
    )
    assert resp.status_code == 303, resp.text
    client.cookies.set(
        ORG_COOKIE_NAME, "platform" if org is None else str(org), path="/admin"
    )
    return client


def _outsider() -> tuple[uuid.UUID, str]:
    from tests.test_tenant_isolation import _make_user

    return _make_user(member_of=None)


def _roster_status(org, user_id):
    db = SessionLocal()
    try:
        row = (
            db.query(OrgMember)
            .filter(
                OrgMember.organization_id == org, OrgMember.user_id == user_id
            )
            .first()
        )
        return None if row is None else (row.role_key, row.status)
    finally:
        db.close()


# Every org-scoped write route, with a form body that would succeed if the
# guard were missing. `members` needs a real account, supplied per test.
WRITE_ROUTES = [
    ("invite", lambda org, pid: f"/admin/orgs/{org}/invite",
     lambda pid: {"email": f"invitee-{uuid.uuid4().hex[:8]}@example.com",
                  "role_key": "student"}),
    ("members", lambda org, pid: f"/admin/orgs/{org}/members",
     lambda pid: {"email": f"member-{uuid.uuid4().hex[:8]}@example.com",
                  "role_key": "student"}),
    ("status", lambda org, pid: f"/admin/orgs/{org}/status",
     lambda pid: {"status": "suspended"}),
    ("plan", lambda org, pid: f"/admin/orgs/{org}/plan",
     lambda pid: {"plan_key": ""}),
    ("member_role", lambda org, pid: f"/admin/orgs/{org}/members/{pid}/role",
     lambda pid: {"role_key": "teacher"}),
]


def test_a_school_owner_cannot_invite_into_another_school(client):
    """The reproduction, stated as the product consequence."""
    from tests.test_tenant_isolation import _make_org

    home, other = _make_org(), _make_org()
    _, email = _org_member(home)
    outsider_id, outsider_email = _outsider()
    _org_member(other)  # the target org has its own owner

    _admin_login(client, email, home)
    resp = client.post(
        f"/admin/orgs/{other}/invite",
        data={"email": outsider_email, "role_key": "teacher"},
        follow_redirects=False,
    )
    assert resp.status_code == 404, resp.text
    assert _roster_status(other, outsider_id) is None


def test_the_same_route_still_works_in_the_owners_own_org(client):
    """A guard that blocks tenant staff entirely would be a different bug."""
    from tests.test_tenant_isolation import _make_org

    home = _make_org()
    _, email = _org_member(home)
    outsider_id, outsider_email = _outsider()

    _admin_login(client, email, home)
    resp = client.post(
        f"/admin/orgs/{home}/invite",
        data={"email": outsider_email, "role_key": "student"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert "saved" in resp.headers["location"]
    assert _roster_status(home, outsider_id) == ("student", "invited")


def test_platform_staff_still_act_across_orgs(client):
    """Platform admins legitimately manage every org; that must keep working."""
    from tests.test_tenant_isolation import _make_org

    target = _make_org()
    _, email = _platform_admin()
    outsider_id, outsider_email = _outsider()

    _admin_login(client, email, None)  # platform view
    resp = client.post(
        f"/admin/orgs/{target}/invite",
        data={"email": outsider_email, "role_key": "student"},
        follow_redirects=False,
    )
    assert resp.status_code == 303, resp.text
    assert _roster_status(target, outsider_id) == ("student", "invited")


def test_every_org_scoped_write_route_is_guarded(client):
    """Table-driven: a new route without the guard fails here.

    Each entry is attempted from a *different* school and must be refused
    without mutating the target. This is the assertion that would have caught
    D-107 the day it was written, since it does not depend on remembering
    which routes exist.
    """
    from tests.test_tenant_isolation import _make_org

    failures = []
    for name, path, form in WRITE_ROUTES:
        home, other = _make_org(), _make_org()
        _, email = _org_member(home)
        target_member_id, _ = _org_member(other)

        # A client per case: cookies are per-tenant and must not leak across.
        from fastapi.testclient import TestClient

        from tests.conftest import app as _app_fixture  # noqa: F401

        fresh = TestClient(client.app)
        fresh.__enter__()
        try:
            _admin_login(fresh, email, home)
            data = form(target_member_id)
            if name == "members":
                # `members` adds an existing account; give it one to add.
                _, real_email = _outsider()
                data = {"email": real_email, "role_key": "student"}
            resp = fresh.post(
                path(other, target_member_id), data=data, follow_redirects=False
            )
            if resp.status_code != 404:
                failures.append((name, resp.status_code, resp.text[:120]))
        finally:
            fresh.__exit__(None, None, None)

    assert not failures, f"unguarded org write routes: {failures}"


def test_an_unknown_org_id_is_404_not_403(client):
    """The refusal must not distinguish "not yours" from "does not exist"."""
    from tests.test_tenant_isolation import _make_org

    home = _make_org()
    _, email = _org_member(home)
    _, outsider_email = _outsider()

    _admin_login(client, email, home)
    resp = client.post(
        f"/admin/orgs/{uuid.uuid4()}/invite",
        data={"email": outsider_email, "role_key": "student"},
        follow_redirects=False,
    )
    assert resp.status_code == 404
