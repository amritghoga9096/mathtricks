"""Phase 35 (D-140): on the deployed role, nobody can sign in.

`users` is one of the twelve tables under RLS, and the policy is:

    organization_id IS NULL
    OR organization_id = NULLIF(current_setting('app.organization_id', true), '')::uuid

Before any authenticated request there is no tenant GUC — that is what
*pre-auth* means. So the policy reduces to `organization_id IS NULL`, and a
school's users have an organization. The first query both login flows make is:

    user = repo.get_user_by_email(db, data["email"])      # login
    user = repo.get_user_by_email(db, data["email"])      # admin_login

On the role production is configured to use, that returns no row for any member
of any organization. Measured with the suite's own RLS harness — the
`mathtricks_app` role, `NOSUPERUSER NOBYPASSRLS`, the role D-087 insists on and
`scripts/grant-app-role.sql` creates:

    POST /admin/login   valid email + valid password
        superuser connection        -> 303   (redirect to the dashboard)
        NOBYPASSRLS connection      -> 401   "Invalid email or password"

D-087's startup guard refuses to boot unless the app connects as that role, so
this is not a hypothetical configuration — it is the only one that passes the
guard, and none of the suite's ~490 tests can see it because they all connect as
`postgres`, which bypasses RLS.

This is not a leak; it is an outage, and it is the mirror image of the defect RLS
exists for. The net is doing its job and catching the application unscoped —
which is the state it was built to make fail closed. What was missing is
explicitness about the one lookup that legitimately has to see across tenants
before a tenant is known.

**Fixed** by naming the window instead of widening the role: migration `0016`
adds `OR current_setting('app.is_preauth', true) = 'on'` to the policy on the
three tables a login must read before it knows a tenant (`users`, `user_roles`,
`org_members`), and `app.db.rls.preauth_scope` sets that GUC for exactly the
pre-authentication call sites, transaction-scoped.

Two things this file learned the hard way, both kept as assertions:

* Fixing `users` alone is not enough. With only that one table widened, the
  lookup found the row and login still answered `401`, because deciding whether
  the account may sign in at all reads `user_roles`/`org_members` too.
* `POST /admin/login` is the admin **UI** handler in `app/modules/admin/router.py`
  and is a separate implementation from `auth.service.admin_login`. Fixing the
  service left the browser login still broken — which is the flow a customer
  actually uses, so it is the one that is measured below.

The last test is the guard on the exemption itself: it fails if a new
`preauth_scope` call site appears without the reviewer noticing.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from tests.conftest import requires_db

pytestmark = requires_db

@pytest.fixture
def deployed_role():
    """Hand the test a callable that points every app session at the scoped role.

    It has to be deferred: the fixture *data* (org, user, level) must be written
    on the privileged connection, and only the requests under measurement should
    run as `mathtricks_app`. A fixture that patched eagerly made its own setup
    fail with `permission denied for table organizations` — which is itself a
    useful reminder that the scoped role cannot seed its own fixtures.
    """
    import sys

    from tests.test_rls import _ensure_scoped_role, _scoped_engine

    saved: dict[str, object] = {}
    engines: list = []

    def activate():
        _ensure_scoped_role()
        # Production grants DML on ALL TABLES (`scripts/grant-app-role.sql`);
        # `_ensure_scoped_role` grants only the twelve tenant tables, which is
        # right for the RLS tests but makes this harness answer
        # "permission denied for table roles" and look like a 500. Match
        # production, or the measurement is of the harness.
        from app.db.session import engine as superuser_engine
        from tests.test_rls import SCOPED_ROLE

        with superuser_engine.connect() as conn:
            conn.execute(
                text(
                    "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES "
                    f"IN SCHEMA public TO {SCOPED_ROLE}"
                )
            )
            conn.execute(
                text(f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {SCOPED_ROLE}")
            )
            conn.commit()
        engine = _scoped_engine()
        engines.append(engine)
        maker = sessionmaker(bind=engine, future=True)
        for module in list(sys.modules.values()):
            name = getattr(module, "__name__", "")
            if name.startswith("app") and hasattr(module, "SessionLocal"):
                if name not in saved:
                    saved[name] = module.SessionLocal
                module.SessionLocal = maker
        return engine

    try:
        yield activate
    finally:
        for module in list(sys.modules.values()):
            name = getattr(module, "__name__", "")
            if name in saved:
                module.SessionLocal = saved[name]
        for engine in engines:
            engine.dispose()


def _school_admin():
    from tests.test_create_ownership import _school_admin as make

    return make()


def _school_student() -> tuple[str, str]:
    """A student who is a member of a school -- the locked-out population.

    The bare `_make_user` account belongs to no organization, and
    `organization_id IS NULL` is a platform row, so it never reproduces D-140.
    """
    from app.core.security import hash_password
    from app.db.session import SessionLocal
    from app.modules.auth import repositories as repo
    from app.modules.orgs import service as org_service
    from tests.test_gamification import STUDENT_PW
    from tests.test_tenant_isolation import _make_org, _make_user

    org = _make_org()
    user_id, email = _make_user()
    db = SessionLocal()
    try:
        user = repo.get_user_by_id(db, user_id)
        user.email = email
        user.password_hash = hash_password(STUDENT_PW)
        db.commit()
        org_service.add_member(
            db, org_id=org, user_id=user_id, role_key="student",
            invited_by=None, status="active",
        )
        db.commit()
        assert user.organization_id == org, "fixture did not put the student in a school"
    finally:
        db.close()
    return email, STUDENT_PW


# ---------------------------------------------------------------------------
# The mechanism, as SQL — no HTTP, no framework
# ---------------------------------------------------------------------------


def test_a_schools_user_row_is_invisible_before_a_tenant_is_known(deployed_role):
    """No GUC ⇒ platform rows only, and every member of a school has an org."""
    org, (email, _) = _school_admin()

    engine = deployed_role()
    with engine.connect() as conn:
        without = conn.execute(
            text("select count(*) from users where email = :e"), {"e": email}
        ).scalar()
        conn.rollback()
        conn.execute(
            text("select set_config('app.organization_id', :v, true)"), {"v": str(org)}
        )
        with_tenant = conn.execute(
            text("select count(*) from users where email = :e"), {"e": email}
        ).scalar()
        conn.rollback()

    assert without == 0, (
        "the pre-auth lookup is expected to be blocked; if this now returns 1 "
        "the policy changed and D-140 needs re-measuring"
    )
    assert with_tenant == 1, (
        "the row exists and is visible once a tenant is bound, so the only "
        "thing between login and the row is the missing GUC"
    )


# ---------------------------------------------------------------------------
# The customer-visible symptom, through the real login endpoints
# ---------------------------------------------------------------------------


def test_a_valid_admin_login_succeeds_on_the_deployed_role(deployed_role):
    """The flow a customer actually uses: the admin *UI* login form.

    This handler lives in `app/modules/admin/router.py`, not in `auth.service`,
    so fixing the service alone left this answering 401.
    """
    from fastapi.testclient import TestClient

    from app.main import create_app
    from tests.test_org_admin_scope import PW

    org, (email, _) = _school_admin()
    deployed_role()  # after the fixture data exists, not before

    with TestClient(create_app()) as deployed:
        resp = deployed.post(
            "/admin/login",
            data={"email": email, "password": PW},
            follow_redirects=False,
        )

    assert resp.status_code == 303, (
        f"a valid admin login answered {resp.status_code}: on the RLS-enforcing "
        "role the pre-auth lookup cannot see an org member"
    )


def test_a_valid_student_login_succeeds_on_the_deployed_role(deployed_role):
    """And this is not admin-only: a school's *student* is locked out too.

    The first version of this test used the bare `_make_user` fixture, whose
    account belongs to no organization — `organization_id IS NULL` is a platform
    row, so that user logged in fine and the test was measuring nothing. The
    population that is actually locked out is everyone in *any* organization.
    """
    from fastapi.testclient import TestClient

    from app.main import create_app

    email, password = _school_student()
    deployed_role()

    with TestClient(create_app()) as deployed:
        resp = deployed.post(
            "/api/v1/auth/login", json={"email": email, "password": password}
        )

    assert resp.status_code == 200, (
        f"a school student's login answered {resp.status_code} on the "
        "RLS-enforcing role"
    )


def test_the_api_admin_login_also_succeeds_on_the_deployed_role(deployed_role):
    """`/api/v1/auth/admin/login` is the *other* implementation, in the service."""
    from fastapi.testclient import TestClient

    from app.main import create_app
    from tests.test_org_admin_scope import PW

    org, (email, _) = _school_admin()
    deployed_role()

    with TestClient(create_app()) as deployed:
        resp = deployed.post(
            "/api/v1/auth/admin/login", json={"email": email, "password": PW}
        )

    assert resp.status_code == 200, (
        f"the API admin login answered {resp.status_code} on the RLS-enforcing role"
    )


def test_the_identity_exemption_is_confined_to_identity_resolution():
    """Guard the exemption: it is only safe while it covers a short list.

    Read statically, because the risk is a *future* call site, and the point is
    that adding one is a decision someone makes deliberately rather than an
    import that looks convenient. If this list grows, say why in SECURITY_REVIEW.

    The four modules are exactly the four places that answer "who is calling,
    and which tenants may they act in" before a tenant is bound.
    """
    import ast
    import pathlib

    root = pathlib.Path(__file__).resolve().parents[1] / "app"
    sites: list[str] = []
    for path in sorted(root.rglob("*.py")):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if not isinstance(node, ast.With):
                continue
            for item in node.items:
                call = item.context_expr
                if (
                    isinstance(call, ast.Call)
                    and isinstance(call.func, ast.Name)
                    and call.func.id == "identity_scope"
                ):
                    sites.append(f"{path.relative_to(root)}:{node.lineno}")

    modules = sorted({site.rsplit(":", 1)[0] for site in sites})
    assert len(sites) == 13, (
        "identity_scope call sites changed -- the RLS exemption grew a new user:\n  "
        + "\n  ".join(sites)
    )
    assert modules == [
        "modules/admin/deps.py",
        "modules/admin/router.py",
        "modules/admin/sessions.py",
        "modules/auth/deps.py",
        "modules/auth/service.py",
    ], (
        "a pre-auth RLS exemption appeared outside the login modules: "
        + ", ".join(sites)
    )


# ---------------------------------------------------------------------------
# The half the first report missed: the request *after* the login.
# ---------------------------------------------------------------------------


def test_an_admin_session_survives_the_next_request(deployed_role):
    """Login succeeding is not sign-in working.

    Restoring a session has the same shape as starting one: the cookie names a
    user, and the user's tenant is behind rows the policy hides. Resolved
    outside the window, `get_admin_user` treated every valid session as invalid
    and redirected to the login form -- a login loop with a 200 on the POST that
    starts it.
    """
    from fastapi.testclient import TestClient

    from app.main import create_app
    from tests.test_org_admin_scope import PW

    org, (email, _) = _school_admin()
    deployed_role()

    with TestClient(create_app()) as deployed:
        login = deployed.post(
            "/admin/login",
            data={"email": email, "password": PW},
            follow_redirects=False,
        )
        assert login.status_code == 303, login.text
        dashboard = deployed.get("/admin/", follow_redirects=False)

    assert dashboard.status_code == 200, (
        f"the dashboard answered {dashboard.status_code} straight after a "
        "successful login -- the session could not be resolved under RLS"
    )


def test_a_students_access_token_works_on_the_next_request(deployed_role):
    """And the API half: `/auth/me` is the first thing a client calls."""
    from fastapi.testclient import TestClient

    from app.main import create_app
    from tests.test_login_under_rls import _school_student

    email, password = _school_student()
    deployed_role()

    with TestClient(create_app()) as deployed:
        login = deployed.post(
            "/api/v1/auth/login", json={"email": email, "password": password}
        )
        assert login.status_code == 200, login.text
        me = deployed.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {login.json()['access_token']}"},
        )

    assert me.status_code == 200, (
        f"/auth/me answered {me.status_code} with a token issued one call earlier"
    )
    assert me.json()["email"] == email
    # The tenant was resolved, so the *tenant-scoped* role is visible -- not the
    # platform view. An empty list here is the subtler failure: it looks like a
    # student with no grants rather than a student whose grants are invisible.
    assert "student" in me.json()["roles"], me.json()["roles"]


# ---------------------------------------------------------------------------
# Over-correction guard: the same credentials work with RLS bypassed.
# ---------------------------------------------------------------------------


def test_the_same_credentials_work_when_rls_is_bypassed(client):
    """If this fails, the defect above is not RLS but a bad fixture."""
    from tests.test_org_admin_scope import PW

    org, (email, _) = _school_admin()

    resp = client.post(
        "/admin/login",
        data={"email": email, "password": PW},
        follow_redirects=False,
    )

    assert resp.status_code == 303
