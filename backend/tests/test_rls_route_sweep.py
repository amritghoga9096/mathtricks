"""Phase 35 (D-140): on the RLS-enforcing role, every page still works.

`test_login_under_rls.py` pins the two doors -- logging in and resolving a
session. This file pins the *rooms*: once a request is authenticated, every
route the app exposes has to behave the same on `mathtricks_app` as it does on
the superuser connection the rest of the suite uses.

Why it exists. The first fix widened `users` only, and login started working
while every authenticated request still failed -- `/admin/` bounced a fresh
admin straight back to the login form. That is invisible to a test that only
checks the login status code, and it is invisible to a test suite that connects
as `postgres`, which bypasses RLS. A sweep is the only thing that notices a
*shape* of failure instead of a named one.

**A sweep is a detector, and a detector that sees nothing is not evidence.**
The first version of this harness iterated `app.routes`, which in this FastAPI
version holds `_IncludedRouter` placeholders rather than the endpoint routes --
it saw 4 paths out of 39, found no problems, and read exactly like a clean bill
of health. So the enumeration is asserted to be complete before it is trusted:
`_get_paths` fails if it finds implausibly few routes.
"""

from __future__ import annotations

from tests.conftest import requires_db
from tests.test_login_under_rls import deployed_role  # noqa: F401  (fixture)

pytestmark = requires_db

# Liveness probes legitimately answer 503 when their dependency is absent. Redis
# is not part of this harness, so `/readyz` is the one route allowed to say so;
# keeping it explicit is better than dropping it, because a 503 from anywhere
# else is a real defect.
DEPENDENCY_PROBES = {"/readyz"}

# Floors, not targets. If the enumeration silently truncates again (the bug this
# file was written after), these fail instead of passing vacuously. They are
# deliberately below the current counts (39 whole-app, 26 under /admin) so that
# adding or removing a page does not need a test edit, while a harness that
# collapses back to four routes does.
MINIMUM_ROUTES = 30
ADMIN_MINIMUM_ROUTES = 20


def _get_paths(
    app, *, prefix: str = "", with_params: bool = False, minimum: int = MINIMUM_ROUTES
) -> list[str]:
    """Every GET path in the app, via the OpenAPI schema.

    `app.routes` is not usable here: included routers are nested, so it lists
    the mounts rather than the endpoints.
    """
    spec = app.openapi()
    paths = sorted(
        path
        for path, operations in spec["paths"].items()
        if "get" in operations
        and path.startswith(prefix)
        and (with_params or "{" not in path)
    )
    assert len(paths) >= minimum, (
        f"route enumeration found only {len(paths)} GET paths -- the harness is "
        "looking at the wrong object again, not at a clean app"
    )
    return paths


def _subject():
    """A student who belongs to a school: the population RLS hid."""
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
            db,
            org_id=org,
            user_id=user_id,
            role_key="student",
            invited_by=None,
            status="active",
        )
        db.commit()
    finally:
        db.close()
    return email, STUDENT_PW


# ---------------------------------------------------------------------------
# The API surface, as a signed-in student
# ---------------------------------------------------------------------------


def test_no_api_route_fails_because_of_rls(deployed_role):  # noqa: F811
    """No 5xx, and nothing that rejects a token issued moments earlier."""
    from fastapi.testclient import TestClient

    from app.main import create_app

    email, password = _subject()
    deployed_role()
    app = create_app()

    with TestClient(app) as client:
        login = client.post(
            "/api/v1/auth/login", json={"email": email, "password": password}
        )
        assert login.status_code == 200, login.text
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        broken: list[str] = []
        for path in _get_paths(app):
            if path in DEPENDENCY_PROBES or path.startswith("/admin"):
                continue
            response = client.get(path, headers=headers)
            # 401 means the session was not resolvable -- the D-140 symptom, and
            # never correct for a token that login just minted.
            if response.status_code >= 500 or response.status_code == 401:
                broken.append(f"{response.status_code} GET {path}")

    assert not broken, "routes failed on the RLS-enforcing role:\n  " + "\n  ".join(broken)


def test_a_dependency_probe_failure_is_not_a_tenant_problem(deployed_role):  # noqa: F811
    """`/readyz` may answer 503 here, and that must be the *only* reason.

    Guards the sweep's one exemption: if this ever returns 401 or 500, the
    exemption above is hiding a real defect.
    """
    from fastapi.testclient import TestClient

    from app.main import create_app

    deployed_role()

    with TestClient(create_app()) as client:
        response = client.get("/readyz")

    assert response.status_code in (200, 503), response.text


# ---------------------------------------------------------------------------
# The admin surface, as a school administrator
# ---------------------------------------------------------------------------


def test_no_admin_page_bounces_back_to_the_login_form(deployed_role):  # noqa: F811
    """The bug that shipped: a valid session, redirected to `/admin/login`.

    A redirect there means `get_admin_user` could not resolve the session, which
    on the deployed role means the identity read failed -- not that the cookie
    was bad, since it was issued one request earlier.
    """
    from fastapi.testclient import TestClient

    from app.main import create_app
    from tests.test_create_ownership import _school_admin
    from tests.test_org_admin_scope import PW

    _, (email, _) = _school_admin()
    deployed_role()
    app = create_app()

    with TestClient(app) as client:
        login = client.post(
            "/admin/login", data={"email": email, "password": PW}, follow_redirects=False
        )
        assert login.status_code == 303, login.text

        bounced: list[str] = []
        broken: list[str] = []
        for path in _get_paths(app, prefix="/admin", minimum=ADMIN_MINIMUM_ROUTES):
            if path == "/admin/login":
                # The door, not a room: signed in, it correctly forwards to the
                # dashboard, so it cannot be judged by the same rule.
                continue
            response = client.get(path, follow_redirects=False)
            location = response.headers.get("location", "")
            if response.status_code in (303, 307) and "/admin/login" in location:
                bounced.append(f"GET {path} -> {location}")
            elif response.status_code >= 500:
                broken.append(f"{response.status_code} GET {path}")
            elif response.status_code not in (200, 403):
                # 403 is legitimate: those pages require a platform-only
                # permission, and a school admin must not have it.
                broken.append(f"{response.status_code} GET {path}")

    assert not bounced, (
        "admin pages redirected to the login form with a session issued one "
        "request earlier:\n  " + "\n  ".join(bounced)
    )
    assert not broken, "admin pages failed:\n  " + "\n  ".join(broken)


def test_a_school_admin_still_cannot_open_platform_only_pages(deployed_role):  # noqa: F811
    """The sweep above tolerates 403; this pins *which* pages earn it.

    Without this, "every page returns 200 or 403" would also pass if the gate
    broke open and everything 403'd, or if a platform page quietly started
    working for a tenant admin. Both are worse than the bug being fixed.
    """
    from fastapi.testclient import TestClient

    from app.main import create_app
    from tests.test_create_ownership import _school_admin
    from tests.test_org_admin_scope import PW

    _, (email, _) = _school_admin()
    deployed_role()
    app = create_app()

    with TestClient(app) as client:
        client.post(
            "/admin/login", data={"email": email, "password": PW}, follow_redirects=False
        )
        statuses = {
            path: client.get(path, follow_redirects=False).status_code
            for path in _get_paths(app, prefix="/admin", minimum=ADMIN_MINIMUM_ROUTES)
        }

    # Platform-staff permissions (`cms.manage`, `settings.manage`,
    # `secrets.manage`, `feature_flags.manage`, `audit.view`, `org.manage`).
    platform_only = [
        path
        for path in statuses
        if path.split("/")[2] in
        {"roles", "audit", "settings", "secrets", "flags", "orgs", "pages", "blog", "messages", "outbox"}
    ]
    assert platform_only, "no platform-only pages found -- the prefix list has drifted"
    for path in platform_only:
        assert statuses[path] == 403, (
            f"{path} answered {statuses[path]} for a school admin; platform-only "
            "pages must stay closed to a tenant role"
        )

    # And the pages their role *does* grant still work.
    assert statuses.get("/admin/") == 200
