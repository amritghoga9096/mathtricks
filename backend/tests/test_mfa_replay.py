"""Phase 21 (D-101): a TOTP code is a one-time password — it must die once used.

**The defect.** Verification asked "is this code correct" and never "has it
already been used". `valid_window=1` makes the same six digits valid for three
30-second steps, and the `mfa_pending` token lives 5 minutes, so one code could
mint session after session:

    challenge #1 (legit):             200  session family issued: True
    challenge #2 (SAME code):         200  session family issued: True
    replayed session can call /auth/me: 200

MFA that survives an eavesdropped code only if the attacker is slow is not MFA.
The eavesdropping scenarios are ordinary ones — shoulder-surfing, a malicious
browser extension reading the page, a phishing proxy that relays the code and
keeps a copy, a code pasted into a chat.

**What is asserted here, and what is not.** These are behaviour tests at the
HTTP/service boundary; they do not reproduce the concurrency (the claim is an
INSERT on a primary key, so the database already serialises it, and D-097/D-099
own the race-testing pattern). Two things matter and both are pinned below:
the second use is refused, and the *first* use still works — a fix that blocks
replay by blocking everyone is not a fix.
"""

from __future__ import annotations

import re
import uuid

import pyotp

from app.core.security import encrypt_secret, hash_password
from app.db.models.auth import MfaUsedStep
from app.db.session import SessionLocal
from app.modules.auth import mfa as mfa_guard
from app.modules.auth import repositories as auth_repo
from tests.conftest import requires_db

pytestmark = requires_db

PW = "Corr3ct-Horse-Battery"


def _mfa_admin(email: str, *, enable: bool = True) -> str:
    """Create a privileged account with MFA already on. Returns the secret."""
    from app.db.models.user import User

    db = SessionLocal()
    try:
        user = User(
            email=email.lower(),
            password_hash=hash_password(PW),
            display_name=email.split("@")[0],
        )
        db.add(user)
        db.flush()
        auth_repo.assign_role(db, user_id=user.id, role_key="platform_admin")
        secret = pyotp.random_base32()
        ciphertext, nonce = encrypt_secret(secret)
        user.mfa_secret_ciphertext = ciphertext
        user.mfa_secret_nonce = nonce
        user.mfa_enabled = enable
        db.commit()
    finally:
        db.close()
    return secret


def _pending_token(client, email: str) -> str:
    resp = client.post(
        "/api/v1/auth/admin/login", json={"email": email, "password": PW}
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body.get("mfa_required") is True, body
    return body["mfa_token"]


def _challenge(client, mfa_token: str, code: str):
    return client.post(
        "/api/v1/auth/admin/mfa/challenge",
        json={"mfa_token": mfa_token, "code": code},
    )


def test_the_api_challenge_refuses_a_replayed_code(client):
    """The defect, at the endpoint an attacker would actually call."""
    email = f"mfareplay-{uuid.uuid4().hex[:8]}@example.com"
    secret = _mfa_admin(email)
    token = _pending_token(client, email)
    code = pyotp.TOTP(secret).now()

    first = _challenge(client, token, code)
    assert first.status_code == 200, first.text
    assert first.json().get("access_token")

    replay = _challenge(client, token, code)
    assert replay.status_code == 401, replay.text
    assert "access_token" not in replay.json()


def test_the_replayed_session_is_not_merely_refused_but_never_issued(client):
    """Two families, one code — count them, don't infer from the status code."""
    email = f"mfafamily-{uuid.uuid4().hex[:8]}@example.com"
    secret = _mfa_admin(email)
    token = _pending_token(client, email)
    code = pyotp.TOTP(secret).now()

    bodies = []
    for _ in range(3):
        resp = _challenge(client, token, code)
        bodies.append(resp.status_code)
    assert bodies == [200, 401, 401], bodies

    # The one session that did get issued still works; no extra family exists.
    from sqlalchemy import func, select

    from app.db.models.auth import RefreshToken

    db = SessionLocal()
    try:
        user = auth_repo.get_user_by_email(db, email)
        families = db.execute(
            select(func.count(func.distinct(RefreshToken.family_id))).where(
                RefreshToken.user_id == user.id
            )
        ).scalar_one()
    finally:
        db.close()
    assert families == 1


def test_a_legitimate_second_login_in_a_later_step_still_works(client):
    """Guard against the obvious over-fix: blocking replay must not block login.

    A user signing in again 30 seconds later has a different code and must be
    let in. Pinned with an explicit step advance rather than a sleep, so the
    test says what it means.
    """
    email = f"mfanext-{uuid.uuid4().hex[:8]}@example.com"
    secret = _mfa_admin(email)
    totp = pyotp.TOTP(secret)

    token_one = _pending_token(client, email)
    assert _challenge(client, token_one, totp.now()).status_code == 200

    # Same account, same secret, next step — a genuinely different code.
    token_two = _pending_token(client, email)
    next_step_code = totp.at(_next_step_seconds())
    assert next_step_code != totp.now()
    assert _challenge(client, token_two, next_step_code).status_code == 200


def _next_step_seconds() -> int:
    """A timestamp inside the step *after* the current one (never flaky)."""
    import time

    return (int(time.time()) // 30 + 1) * 30 + 5


def test_the_spent_step_is_recorded_once_per_user_and_step(client):
    """The claim is keyed by (user, step), so it is bounded, not a growing log."""
    email = f"mfarow-{uuid.uuid4().hex[:8]}@example.com"
    secret = _mfa_admin(email)
    token = _pending_token(client, email)
    code = pyotp.TOTP(secret).now()

    assert _challenge(client, token, code).status_code == 200
    assert _challenge(client, token, code).status_code == 401

    db = SessionLocal()
    try:
        user = auth_repo.get_user_by_email(db, email)
        rows = db.execute(
            select_steps(user.id)
        ).scalars().all()
    finally:
        db.close()
    assert len(rows) == 1, rows


def select_steps(user_id):
    from sqlalchemy import select

    return select(MfaUsedStep.step).where(MfaUsedStep.user_id == user_id)


def test_the_guard_is_shared_by_both_mfa_entry_points(client):
    """API challenge and admin website login must not have separate rules.

    The website path is where a second copy of the verification would quietly
    survive, so it is exercised here rather than trusted to the import.
    """
    email = f"mfaweb-{uuid.uuid4().hex[:8]}@example.com"
    secret = _mfa_admin(email)

    first = client.post(
        "/admin/login",
        data={"email": email, "password": PW},
        follow_redirects=False,
    )
    assert first.status_code == 200, first.text
    assert 'name="mfa_token"' in first.text
    mfa_token = re.search(r'name="mfa_token" value="([^"]+)"', first.text).group(1)

    code = pyotp.TOTP(secret).now()
    ok = client.post(
        "/admin/login",
        data={"email": email, "password": "", "mfa_token": mfa_token, "code": code},
        follow_redirects=False,
    )
    assert ok.status_code == 303, ok.text

    # Same code, same pending token, second browser: must not get a session.
    replay = client.post(
        "/admin/login",
        data={"email": email, "password": "", "mfa_token": mfa_token, "code": code},
        follow_redirects=False,
    )
    assert replay.status_code == 401, replay.text


def test_a_code_from_two_steps_away_is_still_rejected(db_session):
    """`valid_window=1` must not be widened by the single-use bookkeeping.

    Cheap regression guard: identifying which step a code belongs to is new
    code on a security path, and a sloppy implementation could accept far more
    than the adjacent step.
    """
    email = f"mfarange-{uuid.uuid4().hex[:8]}@example.com"
    secret = _mfa_admin(email)
    user = auth_repo.get_user_by_email(db_session, email)
    totp = pyotp.TOTP(secret)

    far_code = totp.at(_next_step_seconds() + 60)  # two steps ahead
    assert not mfa_guard.verify_single_use(
        db_session, user_id=user.id, secret=secret, code=far_code
    )
    db_session.rollback()


def test_a_wrong_code_does_not_burn_the_step(client):
    """Typing a wrong digit then the right one must still work.

    A guard that spent the step on *any* attempt would lock out the ordinary
    fat-finger case — and would hand an attacker a denial-of-service on the
    real user's next login.
    """
    email = f"mfatypo-{uuid.uuid4().hex[:8]}@example.com"
    secret = _mfa_admin(email)
    token = _pending_token(client, email)
    code = pyotp.TOTP(secret).now()
    wrong = f"{int(code) + 1:06d}" if code != "999999" else "000000"

    assert _challenge(client, token, wrong).status_code == 401
    assert _challenge(client, token, code).status_code == 200
