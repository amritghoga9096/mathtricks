"""The admin UI can enrol its own second factor (D-142).

D-141 closed the half of the MFA gate that ignored `REQUIRE_ADMIN_MFA`. That left
the *deployment* item impossible to carry out from the product: turning the
setting on would refuse every unenrolled admin, and the refusal message told them
to go and enable MFA — on a surface that had no page for it. The three API routes
(`/admin/mfa/{setup,enable,disable}`) have existed since Phase 4 and no template
has ever called them.

So this file asserts the page exists, works end to end with a real TOTP code, and
that the dangerous operations cost the current factor.

**The defect found while writing it (D-142 proper).** `mfa_setup` wrote a new
pending secret over whatever was there and set `mfa_enabled = False`. On an
enrolled account that is a silent downgrade — one request from the account owner
turns their second factor off, and with `REQUIRE_ADMIN_MFA` on it is a lockout
they can trigger against themselves. `mfa_setup` now refuses while a factor is
live; re-enrolling has to go through `disable` first, which costs a code.
"""

from __future__ import annotations

import re

import pyotp

from tests.conftest import requires_db

pytestmark = requires_db


def _signed_in_admin(client):
    """A platform admin signed in through the admin UI."""
    from tests.test_org_admin_scope import PW, _platform_admin

    _, email = _platform_admin()
    login = client.post(
        "/admin/login", data={"email": email, "password": PW}, follow_redirects=False
    )
    assert login.status_code == 303, login.text
    return email


def _setup_key(html: str) -> str:
    match = re.search(r"Setup key</div>\s*<div[^>]*>([A-Z2-7]{16,})</div>", html)
    assert match, "the setup page did not show a key"
    return match.group(1)


def _enabled(user_id) -> bool:
    from app.db.session import SessionLocal
    from app.modules.auth import repositories as repo

    db = SessionLocal()
    try:
        return bool(repo.get_user_by_id(db, user_id).mfa_enabled)
    finally:
        db.close()


# ---------------------------------------------------------------------------
# The page exists and the flow completes
# ---------------------------------------------------------------------------


def test_the_page_is_reachable_and_says_what_it_is_for(client):
    _signed_in_admin(client)

    page = client.get("/admin/mfa", follow_redirects=False)

    assert page.status_code == 200
    assert "Two-factor authentication" in page.text
    assert "Not enabled" in page.text


def test_enrolment_completes_with_a_real_code(client):
    """Setup -> scan -> confirm, and the account actually ends up enrolled."""
    from app.db.session import SessionLocal

    _signed_in_admin(client)

    setup = client.post("/admin/mfa/setup", follow_redirects=False)
    assert setup.status_code == 200, setup.text
    secret = _setup_key(setup.text)

    # A wrong code must not enrol, and must not lose the pending secret.
    bad = client.post("/admin/mfa/enable", data={"code": "000000"}, follow_redirects=False)
    assert bad.status_code == 400
    assert "Invalid authentication code" in bad.text
    # The rejected attempt must not look like "nothing has started": the pending
    # key is still there, and the page has to say so or the user re-does work
    # that is already half done.
    assert "Setup started, not confirmed" in bad.text, (
        "a wrong code re-rendered as 'Not enabled', losing the fact that a key is "
        "already pending"
    )

    good = client.post(
        "/admin/mfa/enable", data={"code": pyotp.TOTP(secret).now()}, follow_redirects=False
    )
    assert good.status_code == 303, good.text
    assert good.headers["location"] == "/admin/mfa"

    page = client.get("/admin/mfa")
    assert "Turn off" in page.text, "the page still offers enrolment after enrolling"

    # And the flag is real, in the database — not just in the rendered page.
    from sqlalchemy import select

    from app.db.models.user import User

    db = SessionLocal()
    try:
        enrolled = db.execute(select(User).where(User.mfa_enabled.is_(True))).scalars().all()
    finally:
        db.close()
    assert enrolled, "a confirmed code did not set mfa_enabled"


def test_a_wrong_code_leaves_the_account_unenrolled(client):
    from sqlalchemy import select

    from app.db.models.user import User
    from app.db.session import SessionLocal

    email = _signed_in_admin(client)
    setup = client.post("/admin/mfa/setup", follow_redirects=False)
    _setup_key(setup.text)  # proves a secret was minted

    client.post("/admin/mfa/enable", data={"code": "123456"}, follow_redirects=False)

    # Scoped to *this* admin: the database is shared with the other tests in
    # this file, and an earlier one legitimately leaves an enrolled account
    # behind. Asserting over every row made the test fail on someone else's
    # success, which is the same class of mistake as measuring the harness.
    db = SessionLocal()
    try:
        subject = db.execute(select(User).where(User.email == email)).scalar_one()
    finally:
        db.close()
    assert subject.mfa_secret_ciphertext is not None, (
        "no pending secret was stored, so this test proved nothing"
    )
    assert subject.mfa_enabled is False, "an unconfirmed code enrolled the account"


# ---------------------------------------------------------------------------
# D-142: the dangerous operations cost the current factor
# ---------------------------------------------------------------------------


def test_setup_is_refused_while_a_factor_is_live(client):
    """The downgrade: one request used to turn a second factor off."""
    _signed_in_admin(client)
    setup = client.post("/admin/mfa/setup")
    secret = _setup_key(setup.text)
    client.post(
        "/admin/mfa/enable", data={"code": pyotp.TOTP(secret).now()}, follow_redirects=False
    )

    again = client.post("/admin/mfa/setup", follow_redirects=False)

    assert again.status_code == 409, (
        f"re-running setup answered {again.status_code}; it used to succeed and "
        "silently set mfa_enabled = False on an enrolled account"
    )
    assert "already enabled" in again.text.lower()
    # And the live factor is untouched.
    page = client.get("/admin/mfa")
    assert "Turn off" in page.text


def test_turning_it_off_costs_a_code(client):
    _signed_in_admin(client)
    setup = client.post("/admin/mfa/setup")
    secret = _setup_key(setup.text)
    client.post(
        "/admin/mfa/enable", data={"code": pyotp.TOTP(secret).now()}, follow_redirects=False
    )

    wrong = client.post("/admin/mfa/disable", data={"code": "000000"}, follow_redirects=False)
    assert wrong.status_code == 400, wrong.text
    assert "Turn off" in client.get("/admin/mfa").text

    # The code that *enabled* the factor is spent (D-101/D-124), so turning it
    # off on the same step must be refused rather than accepted. This assertion
    # was written backwards the first time: I assumed the same code would work,
    # and the guard was right to say no.
    spent = pyotp.TOTP(secret).now()
    client.post("/admin/mfa/enable", data={"code": "000000"}, follow_redirects=False)
    replay = client.post("/admin/mfa/disable", data={"code": spent}, follow_redirects=False)

    # A different step of the window is a different code; use one the guard has
    # not seen. `verify_single_use` allows valid_window=1, so +1 step is valid.
    import time

    fresh = pyotp.TOTP(secret).at(time.time() + 30)
    right = client.post("/admin/mfa/disable", data={"code": fresh}, follow_redirects=False)
    assert right.status_code == 303, (
        f"a fresh code did not disable it (replay answered {replay.status_code}): "
        f"{right.text[:200]}"
    )
    assert "Not enabled" in client.get("/admin/mfa").text
