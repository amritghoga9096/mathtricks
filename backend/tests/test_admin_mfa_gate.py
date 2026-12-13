"""D-141: `REQUIRE_ADMIN_MFA` was enforced on one of two admin logins.

The setting exists so a deployment can refuse sign-in to any administrator who
has not enrolled in MFA. Measured with it switched on, against a
`platform_admin` whose `mfa_enabled` is False:

    POST /api/v1/auth/admin/login   ->  403 mfa_required      (correct)
    POST /admin/login               ->  303 -> /admin/        (the hole)
    GET  /admin/                    ->  200, cookie set

So the flag closed the API door and left the browser door open. The admin UI is
the surface that reaches `settings.manage`, `secrets.manage` and
`feature_flags.manage`, which makes it the worse of the two to leave unguarded.

The cause is the same one D-140 kept finding: two implementations of one
security decision in the same module tree. `auth.service.admin_login` asks
"enrolled OR required"; `admin/router.login_submit` asked only "enrolled".

A second, quieter defect sits behind it. When the policy refuses an un-enrolled
admin, there is nothing to challenge them with -- a pending MFA token points at
an account with no secret, so `verify_mfa_and_issue` would reject every code.
Showing the code box anyway would be an offer that cannot complete, so the page
now names the refusal and says what to do about it.
"""

from __future__ import annotations

import pytest

from tests.conftest import requires_db

pytestmark = requires_db


@pytest.fixture
def enforce_mfa():
    """Turn the deployment setting on for one test, then put it back.

    `get_settings` is cached, so the object is patched directly -- the same
    object every call site reads. Restored in `finally` so a failure here cannot
    silently loosen the rest of the suite.
    """
    from app.core.config import get_settings

    settings = get_settings()
    previous = settings.require_admin_mfa
    object.__setattr__(settings, "require_admin_mfa", True)
    try:
        yield settings
    finally:
        object.__setattr__(settings, "require_admin_mfa", previous)


def _unenrolled_platform_admin():
    """A platform admin who has never set MFA up: the population in question."""
    from tests.test_org_admin_scope import _platform_admin

    _, email = _platform_admin()
    return email


# ---------------------------------------------------------------------------
# The defect, at both doors
# ---------------------------------------------------------------------------


def test_the_admin_ui_refuses_an_unenrolled_admin_when_mfa_is_required(
    client, enforce_mfa
):
    from tests.test_org_admin_scope import PW

    email = _unenrolled_platform_admin()

    response = client.post(
        "/admin/login",
        data={"email": email, "password": PW},
        follow_redirects=False,
    )

    assert response.status_code == 200, (
        f"the admin UI answered {response.status_code} for an un-enrolled admin "
        "while REQUIRE_ADMIN_MFA is on; a 303 here means a session cookie was "
        "issued"
    )
    # The refusal has to be legible: no code box, and a sentence saying why.
    assert 'name="code"' not in response.text, (
        "the page offered a code box for an account that has no MFA secret, so "
        "no code could ever succeed"
    )
    assert "must enable multi-factor" in response.text


def test_no_session_is_issued_to_an_unenrolled_admin(client, enforce_mfa):
    """The assertion that matters: not the status code, the cookie."""
    from tests.test_org_admin_scope import PW

    email = _unenrolled_platform_admin()
    client.post("/admin/login", data={"email": email, "password": PW}, follow_redirects=False)

    dashboard = client.get("/admin/", follow_redirects=False)

    assert dashboard.status_code == 303, (
        f"the dashboard answered {dashboard.status_code} without MFA -- the "
        "setting did not stop the sign-in"
    )
    assert "/admin/login" in dashboard.headers.get("location", "")


def test_the_api_still_refuses_and_does_not_regress(client, enforce_mfa):
    """The door that was already right, pinned so a fix here cannot open it."""
    from tests.test_org_admin_scope import PW

    email = _unenrolled_platform_admin()
    response = client.post(
        "/api/v1/auth/admin/login", json={"email": email, "password": PW}
    )

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "mfa_required"


# ---------------------------------------------------------------------------
# Over-correction guard: the setting must not lock out an enrolled admin.
# ---------------------------------------------------------------------------


def test_an_enrolled_admin_still_signs_in_and_is_asked_for_a_code(client, enforce_mfa):
    """Turning the policy on must not break admins who already did the work."""
    import pyotp

    from app.core.security import encrypt_secret
    from app.db.models.user import User
    from app.db.session import SessionLocal
    from app.modules.auth import repositories as auth_repo
    from tests.test_admin_mfa_gate import _new_enrolled_admin  # noqa: F401

    email, secret = _new_enrolled_admin()
    response = client.post(
        "/admin/login", data={"email": email, "password": "Enrolled-Pass-1"},
        follow_redirects=False,
    )

    assert response.status_code == 200
    assert 'name="code"' in response.text, "an enrolled admin was not offered the code box"

    # And the second step works.
    token = _token_from(response.text)
    done = client.post(
        "/admin/login",
        data={"mfa_token": token, "email": email, "password": "", "code": pyotp.TOTP(secret).now()},
        follow_redirects=False,
    )
    assert done.status_code == 303, done.text
    assert client.get("/admin/", follow_redirects=False).status_code == 200

    # keep the imports used (the helper is defined below with its own imports)
    assert User is not None and SessionLocal is not None
    assert auth_repo is not None and encrypt_secret is not None


def _new_enrolled_admin() -> tuple[str, str]:
    """A platform admin with MFA already enabled. Returns (email, secret)."""
    import uuid as _uuid

    import pyotp

    from app.core.security import encrypt_secret, hash_password
    from app.db.models.user import User
    from app.db.session import SessionLocal
    from app.modules.auth import repositories as auth_repo

    email = f"enrolled-{_uuid.uuid4().hex[:8]}@example.com"
    secret = pyotp.random_base32()
    ciphertext, nonce = encrypt_secret(secret)
    db = SessionLocal()
    try:
        user = User(
            email=email,
            password_hash=hash_password("Enrolled-Pass-1"),
            display_name="enrolled",
        )
        db.add(user)
        db.flush()
        auth_repo.assign_role(db, user_id=user.id, role_key="platform_admin")
        user.mfa_secret_ciphertext = ciphertext
        user.mfa_secret_nonce = nonce
        user.mfa_enabled = True
        db.commit()
    finally:
        db.close()
    return email, secret


def _token_from(html: str) -> str:
    import re

    match = re.search(r'name="mfa_token" value="([^"]+)"', html)
    assert match, "the confirm form had no mfa_token"
    return match.group(1)
