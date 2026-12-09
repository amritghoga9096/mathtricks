"""Phase 29 (D-127): the documented unlock path does not unlock.

`SECURITY_REVIEW.md` §5 item 0 records that login lockout is by design and that
the usual answer is "unlock via verified email". The lockout half is by design;
the *recovery* half was never built, and it is not a product decision — it is a
missing line.

Verified end to end, through the real endpoints:

    attacker: 6 wrong passwords           -> account budget spent
    victim:   POST /auth/password/forgot  -> 200, mail queued
    victim:   POST /auth/password/reset   -> 200, password changed
    victim:   POST /auth/login            -> 429

So the owner proves control of the mailbox, sets a new password, and still
cannot sign in. Proving ownership of the account is strictly stronger evidence
than typing the password was, and the limiter does not know it happened.

That also means the lockout is a **free, renewable denial of service**: an
attacker with the account's email address can keep the window full indefinitely
at 5 requests per minute, and the legitimate user has no way out at all — the
one documented remedy does not work.
"""

import re
import uuid

from sqlalchemy import select

from app.db.models.email_outbox import EmailOutbox
from app.db.session import SessionLocal
from tests.conftest import requires_db

pytestmark = requires_db

OLD_PW = "Lockout-Old-1"
NEW_PW = "Lockout-New-2"


def _verified_user() -> str:
    from app.core.security import hash_password
    from app.modules.auth import repositories as auth_repo

    email = f"lockout-{uuid.uuid4().hex[:10]}@example.com"
    db = SessionLocal()
    try:
        auth_repo.create_user(
            db,
            email=email,
            password_hash=hash_password(OLD_PW),
            display_name="Lockout Person",
            email_verified=True,
        )
        db.commit()
    finally:
        db.close()
    return email


def _burn_the_budget(client, email: str, attempts: int = 6) -> None:
    for _ in range(attempts):
        client.post("/api/v1/auth/login", json={"email": email, "password": "wrong"})


def _reset_token(email: str) -> str:
    db = SessionLocal()
    try:
        row = (
            db.execute(
                select(EmailOutbox)
                .where(EmailOutbox.to_email == email)
                .order_by(EmailOutbox.created_at.desc())
            )
            .scalars()
            .first()
        )
        assert row is not None, "no reset mail was queued"
        match = re.search(r"token=([A-Za-z0-9_\-\.]+)", row.body_text or "")
        assert match, f"no token in the mail: {row.body_text[:200]!r}"
        return match.group(1)
    finally:
        db.close()


def test_a_verified_password_reset_clears_the_login_lockout(client):
    """Proving the mailbox is stronger evidence than typing the password was."""
    email = _verified_user()
    _burn_the_budget(client, email)

    # The lockout is real: the correct old password is refused.
    assert client.post(
        "/api/v1/auth/login", json={"email": email, "password": OLD_PW}
    ).status_code == 429

    # The owner recovers the account the documented way.
    assert client.post("/api/v1/auth/password/forgot", json={"email": email}).status_code == 200
    token = _reset_token(email)
    assert client.post(
        "/api/v1/auth/password/reset", json={"token": token, "new_password": NEW_PW}
    ).status_code == 200

    resp = client.post("/api/v1/auth/login", json={"email": email, "password": NEW_PW})
    assert resp.status_code != 429, (
        "the user proved control of their mailbox, set a new password, and is "
        "still locked out — so the documented unlock path does not unlock"
    )


def test_a_reset_does_not_unlock_a_different_account(client):
    """The unlock must follow the account that proved ownership, not the address."""
    burnt = _verified_user()
    other = _verified_user()
    _burn_the_budget(client, burnt)

    # `other` resets their own password; `burnt` must stay locked out.
    client.post("/api/v1/auth/password/forgot", json={"email": other})
    token = _reset_token(other)
    client.post(
        "/api/v1/auth/password/reset", json={"token": token, "new_password": NEW_PW}
    )

    assert client.post(
        "/api/v1/auth/login", json={"email": burnt, "password": OLD_PW}
    ).status_code == 429, (
        "one account's reset cleared another account's lockout"
    )


def test_the_offender_is_still_throttled_after_recovery(client):
    """Unlocking must not become "the limiter stops working after any reset"."""
    email = _verified_user()
    _burn_the_budget(client, email)
    client.post("/api/v1/auth/password/forgot", json={"email": email})
    token = _reset_token(email)
    client.post(
        "/api/v1/auth/password/reset", json={"token": token, "new_password": NEW_PW}
    )

    # The recovery spent the budget, but guessing resumes on fresh attempts.
    statuses = [
        client.post(
            "/api/v1/auth/login", json={"email": email, "password": "wrong-again"}
        ).status_code
        for _ in range(8)
    ]
    assert 429 in statuses, "wrong passwords after a reset were never limited again"
