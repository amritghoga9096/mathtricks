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

**Not fixed here.** The remedy is a design decision with more than one defensible
answer — a narrow `SECURITY DEFINER` lookup, a marked bypass transaction for the
pre-auth endpoints only, or moving the identity lookup off the RLS-covered read
path — and picking wrong silently weakens the net that just proved it works. So
the choice is left visible rather than guessed, and the regression is now
measurable. The strict xfails turn red the moment someone fixes it, which is the
signal to delete them and keep the assertions.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from tests.conftest import requires_db

pytestmark = requires_db

BROKEN = pytest.mark.xfail(
    strict=True,
    reason="D-140: the pre-auth user lookup is RLS-blocked on the deployed role",
)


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


@BROKEN
def test_a_valid_admin_login_succeeds_on_the_deployed_role(deployed_role):
    """What *should* happen. Currently 401 — hence the strict xfail."""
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


@BROKEN
def test_a_valid_student_login_succeeds_on_the_deployed_role(deployed_role):
    """The API path does not even fail quietly — it answers 500."""
    from fastapi.testclient import TestClient

    from app.main import create_app
    from tests.test_gamification import STUDENT_PW, _make_user

    email = f"rls-login-{uuid.uuid4().hex[:8]}@example.com"
    _make_user(email, STUDENT_PW, "student")
    deployed_role()

    with TestClient(create_app()) as deployed:
        resp = deployed.post(
            "/api/v1/auth/login", json={"email": email, "password": STUDENT_PW}
        )

    assert resp.status_code == 200, (
        f"a valid student login answered {resp.status_code} on the "
        "RLS-enforcing role"
    )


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
