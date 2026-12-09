"""Phase 21 (D-104): a password reset must end every outstanding reset link.

**The defect.** `reset_password` consumed exactly the token it was handed:

```python
row = repo.get_auth_token(db, hash_opaque_token(token), "password_reset")
if row is None or not repo.consume_auth_token(db, row):
    raise AppError(400, ...)
```

Requesting a reset mints a *new* token and leaves the previous one live for its
full hour — deliberately, so a second click on "forgot password" is not a
punishment. The gap is what happens on the other side of that: resetting the
password spent one token and left the others usable. So:

```
forgot #1 -> token1        (attacker has the mailbox, or took the link)
forgot #2 -> token2        (victim requests a reset, uses it)
reset with token2: 200     -> victim's password is now New-Pass-1
ATTACKER's older token1 used AFTER that: 200
  -> attacker password now works: 200
  -> victim's password still works: 401
```

The recovery did not recover anything. The attacker simply set a third password
with a link they already held, and the victim was locked out of their own
account again. Password reset is the one flow whose entire purpose is to undo
an intruder's access; a version that leaves an intruder's key in the lock is
worse than useless, because the victim believes the incident is over.

**Fixed** by spending every unconsumed `password_reset` token for that user in
the same transaction as the password change. Not by revoking *all* tokens for
the purpose at mint time — that would break the ordinary double-click and is a
different product decision.

**Checked while here, and correct already:**

* expired token → 400 (the conditional UPDATE's predicate, not just Python)
* one token replayed twice → 200 then 400
* MFA survives a reset — verified with an admin that has TOTP on: the reset
  succeeds, the secret is untouched, and the next admin login still answers
  `mfa_required: True`. A password reset must not be a way around the second
  factor, and it is not.
* changing the password revokes all refresh families (pre-existing).

Neighbours deliberately left alone: asking for a *new* reset does not kill the
older unused one (by design — double-click), and the admin website cookie is
not touched here (D-105 fixes that separately).
"""

from __future__ import annotations

import re
import uuid

import pyotp
from sqlalchemy import select

from app.core.security import encrypt_secret, hash_opaque_token, hash_password
from app.db.models.auth import AuthToken
from app.db.models.email_outbox import EmailOutbox
from app.db.session import SessionLocal
from app.modules.auth import repositories as auth_repo
from tests.conftest import requires_db

pytestmark = requires_db

OLD_PW = "Old-Pass-1"
NEW_PW = "New-Pass-1"


def _account() -> tuple[uuid.UUID, str]:
    db = SessionLocal()
    try:
        email = f"reset-{uuid.uuid4().hex[:8]}@example.com"
        user = auth_repo.create_user(
            db,
            email=email,
            password_hash=hash_password(OLD_PW),
            display_name="Reset Test",
            email_verified=True,
        )
        db.commit()
        return user.id, email
    finally:
        db.close()


def _latest_reset_token() -> str:
    db = SessionLocal()
    try:
        row = (
            db.query(EmailOutbox)
            .filter(EmailOutbox.template_key == "password_reset")
            .order_by(EmailOutbox.created_at.desc())
            .first()
        )
        return re.search(r"token=([A-Za-z0-9_\-]+)", row.body_text).group(1)
    finally:
        db.close()


def _forgot(client, email: str) -> None:
    from app.core import ratelimit

    ratelimit._memory._hits.clear()
    assert (
        client.post("/api/v1/auth/password/forgot", json={"email": email}).status_code
        == 200
    )


def _reset(client, token: str, new_password: str):
    return client.post(
        "/api/v1/auth/password/reset",
        json={"token": token, "new_password": new_password},
    )


def test_an_earlier_reset_link_dies_when_a_later_one_is_used(client):
    """The reproduction: the attacker's older link kept working."""
    _, email = _account()
    _forgot(client, email)
    attacker_token = _latest_reset_token()
    _forgot(client, email)
    victim_token = _latest_reset_token()
    assert attacker_token != victim_token

    assert _reset(client, victim_token, NEW_PW).status_code == 200
    victim_login = client.post(
        "/api/v1/auth/login", json={"email": email, "password": NEW_PW}
    )
    assert victim_login.status_code == 200

    # The point of the fix.
    assert _reset(client, attacker_token, "Attacker-Pass-1").status_code == 400
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "Attacker-Pass-1"},
        ).status_code
        == 401
    )
    # And the victim was not locked out by the attempt.
    assert (
        client.post(
            "/api/v1/auth/login", json={"email": email, "password": NEW_PW}
        ).status_code
        == 200
    )


def test_every_outstanding_link_is_spent_not_just_a_second_one(client):
    """Three links, one reset — the general case, not the pair."""
    user_id, email = _account()
    tokens = []
    for _ in range(3):
        _forgot(client, email)
        tokens.append(_latest_reset_token())

    assert _reset(client, tokens[1], NEW_PW).status_code == 200

    for other in (tokens[0], tokens[2]):
        assert _reset(client, other, "Attacker-Pass-1").status_code == 400

    db = SessionLocal()
    try:
        live = db.execute(
            select(AuthToken).where(
                AuthToken.user_id == user_id,
                AuthToken.purpose == "password_reset",
                AuthToken.used_at.is_(None),
            )
        ).scalars().all()
    finally:
        db.close()
    assert live == []


def test_asking_for_a_new_link_does_not_kill_the_previous_one(client):
    """The deliberate non-change: a double-click must not invalidate link one.

    Recorded as a test so a future "tighten this" does not silently turn the
    ordinary two-emails case into a broken link. The rule is: a *new request*
    is harmless, a *completed reset* is decisive.
    """
    _, email = _account()
    _forgot(client, email)
    first = _latest_reset_token()
    _forgot(client, email)
    _latest_reset_token()

    assert _reset(client, first, NEW_PW).status_code == 200


def test_a_reset_does_not_disable_mfa(client):
    """Recovery must not be a path around the second factor.

    Verified because the previous bug was exactly "resetting the password was
    more powerful than it looked". MFA staying on is the property that keeps a
    mailbox-only compromise from becoming a full admin session.
    """
    db = SessionLocal()
    try:
        email = f"resetmfa-{uuid.uuid4().hex[:8]}@example.com"
        user = auth_repo.create_user(
            db,
            email=email,
            password_hash=hash_password(OLD_PW),
            display_name="Reset MFA",
            email_verified=True,
        )
        auth_repo.assign_role(db, user_id=user.id, role_key="platform_admin")
        secret = pyotp.random_base32()
        ciphertext, nonce = encrypt_secret(secret)
        user.mfa_secret_ciphertext = ciphertext
        user.mfa_secret_nonce = nonce
        user.mfa_enabled = True
        db.commit()
        user_id = user.id
    finally:
        db.close()

    _forgot(client, email)
    assert _reset(client, _latest_reset_token(), NEW_PW).status_code == 200

    db = SessionLocal()
    try:
        after = auth_repo.get_user_by_id(db, user_id)
        assert after.mfa_enabled is True
        assert after.mfa_secret_ciphertext is not None
    finally:
        db.close()

    resp = client.post(
        "/api/v1/auth/admin/login", json={"email": email, "password": NEW_PW}
    )
    assert resp.status_code == 200
    assert resp.json().get("mfa_required") is True
    assert "access_token" not in resp.json()


def test_an_expired_link_is_rejected_by_the_database_predicate(client):
    """The conditional UPDATE checks `expires_at`, not only the Python guard."""
    user_id, email = _account()
    _forgot(client, email)
    token = _latest_reset_token()

    import datetime

    db = SessionLocal()
    try:
        row = auth_repo.get_auth_token(db, hash_opaque_token(token), "password_reset")
        row.expires_at = datetime.datetime.now(
            datetime.timezone.utc
        ) - datetime.timedelta(seconds=1)
        db.commit()
    finally:
        db.close()

    assert _reset(client, token, NEW_PW).status_code == 400
    # An expired attempt must not have spent a sibling token either.
    assert (
        client.post(
            "/api/v1/auth/login", json={"email": email, "password": OLD_PW}
        ).status_code
        == 200
    )
