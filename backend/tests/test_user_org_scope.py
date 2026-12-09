"""Phase 32 (D-135): `users.view` and `org.manage` are held by *tenant* roles,
and the pages behind them were written as if only platform staff held them.

`require_admin_permission("org.manage")` asks whether the caller holds that
permission **somewhere**. It does not ask *where*. So the correct question is not
"does this person have the permission" but "does this permission reach this
row" — and the user-management and org-management pages never asked the second
one.

Verified as a plain school owner / school admin, with no platform role:

```
GET  /admin/users                      -> 200, every other school's email + name
GET  /admin/users/<other school user>  -> 200
POST /admin/users/<other school user>/suspend  -> 303, status = suspended
GET  /admin/users?q=<their email>      -> their row
GET  /admin/orgs                       -> 200, every school's name + member count
POST /admin/orgs                       -> 303, created a brand-new organization
```

`/admin/orgs/<id>` has carried `_assert_acting_org` since D-107, and the write
routes since then too — the check exists, it just was not applied to the list or
to the user surface, which is a different module. The rule is the same
everywhere: platform staff (no active tenant) reach every row; tenant staff reach
their own tenant's rows and nothing else.

The user surface is the harder half, because `User` is not tenant-owned: it has
an organization pointer and a membership table. "Mine" means *shares a tenant with
me*, which is what `visible_user_ids` answers.
"""

import uuid

from sqlalchemy import select

from app.db.models.organization import Organization
from app.db.models.user import User
from app.db.session import SessionLocal
from tests.conftest import requires_db

pytestmark = requires_db


def _school_admin(client, role: str = "org_owner"):
    """Log in as tenant staff of a fresh school. Returns (org_id, email)."""
    from tests.test_org_admin_scope import _admin_login, _org_member
    from tests.test_tenant_isolation import _make_org

    org = _make_org()
    _, email = _org_member(org, role=role)
    _admin_login(client, email, org)
    return org, email


def _foreign_user() -> tuple[uuid.UUID, str, str]:
    """A user belonging to a different school. Returns (id, email, display_name)."""
    from tests.test_tenant_isolation import _make_org, _make_user

    other_org = _make_org()
    user_id, email = _make_user(member_of=other_org)
    return user_id, email, f"learner-{email.split('@')[0][-6:]}"


def test_users_page_does_not_list_another_schools_users(client):
    _school_admin(client)
    _, email, name = _foreign_user()

    page = client.get("/admin/users")
    assert page.status_code == 200
    assert email not in page.text, "another school's user email is listed"
    assert name not in page.text, "another school's user name is listed"


def test_user_search_cannot_find_another_schools_user(client):
    """The search box must not be a membership oracle either."""
    _school_admin(client)
    _, email, _ = _foreign_user()

    page = client.get(f"/admin/users?q={email}")
    assert page.status_code == 200
    # The query is echoed back into the input's value, so look in the results
    # table rather than the whole page.
    rows = page.text.split("<tbody", 1)[-1]
    assert "No users match." in rows, (
        "searching by email reveals whether an account exists elsewhere"
    )


def test_dashboard_does_not_show_another_schools_users(client):
    _school_admin(client)
    _, email, _ = _foreign_user()

    page = client.get("/admin/")
    assert page.status_code == 200
    assert email not in page.text, "the dashboard's 'recent users' panel is every user in the product"


def test_user_detail_is_404_for_another_schools_user(client):
    _school_admin(client)
    other_id, email, _ = _foreign_user()

    page = client.get(f"/admin/users/{other_id}")
    assert page.status_code == 404, (
        f"a school can open another school's user page ({page.status_code})"
    )
    assert email not in page.text


def test_a_tenant_owner_cannot_suspend_another_schools_user(client):
    """The write side, which is the one that damages another tenant."""
    _school_admin(client, role="org_owner")
    other_id, _, _ = _foreign_user()

    resp = client.post(f"/admin/users/{other_id}/suspend", follow_redirects=False)
    assert resp.status_code in (403, 404), resp.status_code

    db = SessionLocal()
    try:
        row = db.execute(select(User).where(User.id == other_id)).scalar_one()
        assert row.status == "active", "another school's user was suspended"
    finally:
        db.close()


def test_orgs_page_does_not_list_other_schools(client):
    _school_admin(client)
    from tests.test_tenant_isolation import _make_org

    other_org = _make_org()
    db = SessionLocal()
    try:
        name = db.execute(
            select(Organization).where(Organization.id == other_org)
        ).scalar_one().name
    finally:
        db.close()

    page = client.get("/admin/orgs")
    assert page.status_code == 200
    assert name not in page.text, "every school's name and member count is listed"


def test_a_tenant_owner_cannot_create_an_organization(client):
    """`org.manage` is held by `org_owner`; creating a *new* tenant is platform work."""
    _school_admin(client, role="org_owner")
    slug = f"rogue-{uuid.uuid4().hex[:8]}"

    resp = client.post(
        "/admin/orgs", data={"name": "Rogue", "slug": slug}, follow_redirects=False
    )
    assert resp.status_code in (403, 404), resp.status_code

    db = SessionLocal()
    try:
        made = db.execute(
            select(Organization).where(Organization.slug == slug)
        ).scalar_one_or_none()
        assert made is None, "a school owner created a new organization"
    finally:
        db.close()


def test_a_school_admin_still_sees_its_own_users(client):
    """The guard against over-correction: `users.view` must still show colleagues."""
    from tests.test_tenant_isolation import _make_user

    org, _ = _school_admin(client, role="org_admin")
    colleague_id, colleague_email = _make_user(member_of=org)
    db = SessionLocal()
    try:
        assert db.execute(select(User).where(User.id == colleague_id)).scalar_one()
    finally:
        db.close()

    page = client.get("/admin/users")
    assert page.status_code == 200
    assert colleague_email in page.text, "a school admin cannot see its own colleagues"

    detail = client.get(f"/admin/users/{colleague_id}")
    assert detail.status_code == 200, "a school admin cannot open a colleague's page"


def test_platform_staff_still_see_everything(client):
    """No active tenant means platform, as everywhere else."""
    from tests.test_org_admin_scope import _admin_login, _platform_admin

    _, email = _platform_admin()
    _admin_login(client, email, None)
    _, foreign_email, _ = _foreign_user()

    users = client.get("/admin/users")
    assert users.status_code == 200
    assert foreign_email in users.text, "platform staff lost the user list"

    orgs = client.get("/admin/orgs")
    assert orgs.status_code == 200


def test_visible_user_ids_is_exactly_my_tenants(client):
    """The predicate itself, so the pages cannot disagree about "mine"."""
    from app.modules.admin import scope as admin_scope

    org, _ = _school_admin(client, role="org_admin")
    inside_id, _ = __import__("tests.test_tenant_isolation", fromlist=["_make_user"])._make_user(
        member_of=org
    )
    outside_id, _, _ = _foreign_user()

    db = SessionLocal()
    try:
        ids = admin_scope.visible_user_ids(db, org)
        assert inside_id in ids
        assert outside_id not in ids
        assert admin_scope.visible_user_ids(db, None) is None  # platform = everything
    finally:
        db.close()


def test_no_admin_page_queries_users_or_orgs_without_a_scope():
    """The sweep. `User` and `Organization` are only product-wide for platform
    staff, and the permission that gates them is held by tenant roles -- so a
    query over either from an admin page must carry a scope."""
    import ast
    import pathlib

    app = pathlib.Path(__file__).resolve().parents[1] / "app"
    scoped_models = {"User", "Organization"}
    allowed = {
        # Repositories and the scope helper are where the predicate lives.
        "repositories.py",
        "scope.py",
        # `_assert_org_usable` fetches the organization the caller is *acting in*,
        # by id, to check whether it is suspended. That is the tenant itself, so
        # there is nothing to narrow.
        "deps.py",
    }
    offenders = []
    for path in sorted(app.rglob("*.py")):
        if path.name in allowed:
            continue
        tree = ast.parse(path.read_text(), filename=str(path))
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            body = ast.unparse(fn)
            for node in ast.walk(fn):
                if not isinstance(node, ast.Call):
                    continue
                name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
                if name != "select" or not node.args:
                    continue
                if getattr(node.args[0], "id", None) not in scoped_models:
                    continue
                # A scope is either the helper, the tenant column, or a
                # membership set the function obtained itself (the switcher
                # lists only the orgs the user belongs to).
                if any(
                    marker in body
                    for marker in (
                        "visible_user_ids",
                        "visible_org_ids",
                        "organization_id",
                        "org_ids",
                        "_memberships",
                    )
                ):
                    continue
                offenders.append(f"{path.relative_to(app.parent)}:{node.lineno} in {fn.name}()")
    assert not offenders, (
        "these select from User/Organization with no scope, and the permission "
        "gating them is held by tenant roles (D-135):\n  " + "\n  ".join(offenders)
    )
