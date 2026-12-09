"""Phase 28 (D-126): the lockout weapon D-098 closed is open on two other routes.

D-098 found that an IP-only login limiter is a **lockout weapon**: five wrong
passwords for someone else's address and the real user cannot sign in with the
right one. `rate_limit` gained a `subject` argument so a route can count against
the *account* as well as the address, and `auth_login` adopted it:

    login_limiter = rate_limit_dependency(
        "auth_login", limit=5, window_seconds=60, subject_field="email"
    )

Two routes that also accept credentials never did, so each is back to being a
weapon on a shared address — a school computer lab, an office NAT, or any
deployment where many admins sit behind one egress IP:

* `POST /admin/login`      — the admin website. Verified: an attacker burns the
  budget, then the victim's **correct** password returns 429.
* `POST /api/v1/auth/admin/mfa/challenge` — a 5-attempt budget keyed only by IP
  (`rl:auth_mfa:<ip>`), so five wrong codes anywhere spend it for every admin
  behind that address.

The fix is not a new mechanism — it is applying the existing one to the routes
that take credentials. That is the same "one of a pair" shape as D-114/115/116/
120/121/122, one layer out: not a tenant filter this time, but a *subject*.
"""

import uuid

import pyotp
import pytest

from app.db.session import SessionLocal
from tests.conftest import requires_db

pytestmark = requires_db

PW = "Subj3ct-Pass-1"


def _admin_user(role: str = "platform_admin", mfa: bool = False):
    """A real admin account; returns (email, secret or None)."""
    from app.core.security import hash_password
    from app.modules.auth import repositories as auth_repo
    from app.modules.auth import service as auth_service
    from app.modules.auth.deps import RequestContext

    email = f"subj-{uuid.uuid4().hex[:10]}@example.com"
    db = SessionLocal()
    try:
        user = auth_repo.create_user(
            db,
            email=email,
            password_hash=hash_password(PW),
            display_name="Subject Person",
            email_verified=True,
        )
        db.commit()
        auth_repo.assign_role(db, user_id=user.id, role_key=role)
        db.commit()
        secret = None
        if mfa:
            ctx = RequestContext(
                ip="127.0.0.1", request_id="t", user_agent="pytest", organization_id=None
            )
            setup = auth_service.mfa_setup(db, user, ctx)
            auth_service.mfa_enable(db, user, pyotp.TOTP(setup["secret"]).now(), ctx)
            secret = setup["secret"]
        return email, secret
    finally:
        db.close()


@pytest.fixture(autouse=True)
def _clean_limiters():
    """Each test starts with empty counters; the in-memory store is global."""
    from app.core import ratelimit

    ratelimit._memory._hits.clear()
    yield
    ratelimit._memory._hits.clear()


def test_a_second_admin_behind_the_same_address_is_not_locked_out(client):
    """The exact D-098 scenario, on the admin website this time.

    The victim here is a *different person at the same address* -- a school
    computer lab, an office NAT. Before the fix, one attacker's attempts turned
    this admin's correct password into a 429.

    Note what is deliberately not asserted: that the *attacked* account can
    still sign in. It cannot, and should not -- five wrong passwords are five
    wrong passwords, and refusing the sixth is the limit working as designed.
    The bug was never "the attacked account is throttled"; it was "an unrelated
    account on the same network pays for it".
    """
    attacked, _ = _admin_user()
    bystander, _ = _admin_user()

    # Somebody spends the budget on `attacked` from this address.
    for _ in range(8):
        client.post(
            "/admin/login", data={"email": attacked, "password": "wrong-password"}
        )

    resp = client.post(
        "/admin/login",
        data={"email": bystander, "password": PW},
        follow_redirects=False,
    )
    assert resp.status_code != 429, (
        "an admin who did nothing is locked out by attempts on someone else's "
        "account from the same address"
    )


def test_an_offender_is_still_throttled_on_its_own_account(client):
    """Not "remove the limit": the account under attack must still be limited."""
    email, _ = _admin_user()

    statuses = []
    for _ in range(12):
        r = client.post(
            "/admin/login", data={"email": email, "password": "wrong-password"}
        )
        statuses.append(r.status_code)

    assert 429 in statuses, (
        "an account hammered with wrong passwords was never throttled"
    )


def test_the_ip_still_acts_as_a_loose_backstop():
    """Per-account limiting must not remove the per-address limit entirely."""
    from app.core.ratelimit import rate_limit

    class _Req:
        class client:  # noqa: N801 - mirroring Starlette's shape
            host = "203.0.113.9"

    emails = [f"nobody{i}-{uuid.uuid4().hex[:6]}@example.com" for i in range(40)]
    blocked = 0
    for email in emails:
        try:
            rate_limit(_Req(), "probe_bucket", 5, 60, subject=email)
        except Exception:
            blocked += 1
    assert blocked, "spraying many accounts from one address was never blocked"


def _mfa_token(client, email: str) -> str:
    from app.core import ratelimit

    ratelimit._memory._hits.clear()  # isolate the MFA bucket from the login bucket
    resp = client.post(
        "/api/v1/auth/admin/login", json={"email": email, "password": PW}
    )
    assert "mfa_token" in resp.json(), resp.text
    return resp.json()["mfa_token"]


def test_mfa_wrong_codes_are_counted_against_the_account(client):
    """Five wrong codes for *this* token must not read as "the attacker guessed"."""
    email, secret = _admin_user(mfa=True)
    token = _mfa_token(client, email)

    for _ in range(6):
        client.post(
            "/api/v1/auth/admin/mfa/challenge",
            json={"mfa_token": token, "code": "000000"},
        )
    resp = client.post(
        "/api/v1/auth/admin/mfa/challenge",
        json={"mfa_token": token, "code": "000000"},
    )
    assert resp.status_code == 429, "the MFA challenge is not throttled at all"

    # The account is the thing being attacked, and its own budget is spent.
    from app.core import ratelimit

    keys = [k for k in ratelimit._memory._hits if "auth_mfa" in k]
    assert any("acct:" in k for k in keys), (
        "MFA attempts are counted per address only, so five wrong codes anywhere "
        f"spend the budget for every admin behind it (keys: {keys})"
    )
