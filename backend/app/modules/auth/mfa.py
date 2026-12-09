"""TOTP verification with a single-use guarantee (Phase 21, D-101).

The problem was not "is this code correct" — `pyotp.TOTP.verify` answers that —
but "has this code already been used". A one-time password that can be replayed
is not one-time, and both MFA entry points had the hole:

* `auth/service.mfa_challenge` (API, `/api/v1/auth/admin/mfa/challenge`)
* `admin/sessions.verify_mfa_and_issue` (admin website login)

Both now go through this module so no path can drift back into accepting a
spent code. There is exactly one implementation on purpose: the second copy is
how the first one gets forgotten.

**Why the database decides.** The claim is an `INSERT` into `mfa_used_steps`
keyed by `(user_id, step)`. Two requests racing on the same code both verify
cryptographically; only one wins the insert, and the loser sees an
`IntegrityError` and is refused. A process-local set would have been a
one-line fix and wrong the moment the app runs more than one worker — which in
production it does (`uvicorn --workers`, or two containers behind nginx).
"""

from __future__ import annotations

import uuid

import pyotp
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.security import decrypt_secret
from app.db.models.auth import MfaUsedStep

# Code was correct but has already been spent. Deliberately the same generic
# message as a wrong code: telling a replayer "that one was valid, just old"
# confirms they hold a real code, which is the thing worth knowing.
REUSE_MESSAGE = "Invalid authentication code"


def _now_step(period: int = 30) -> int:
    import time

    return int(time.time()) // period


def verify_single_use(
    db: Session,
    *,
    user_id: uuid.UUID,
    secret: str,
    code: str,
) -> bool:
    """True if `code` is valid for `secret` and its step has not been spent.

    Spends the step as a side effect (flushes, does not commit) so the caller's
    own transaction decides when it becomes durable — same discipline as the
    rest of the auth service.
    """
    totp = pyotp.TOTP(secret)
    step_now = _now_step()
    # `valid_window=1` accepts the previous, current and next step. We must
    # identify *which* step the code belongs to before spending it: spending
    # the current step when the caller sent the previous one would let the
    # current step be used again, and would reject a second login in the next
    # step that is perfectly legitimate.
    matched: int | None = None
    for candidate in (step_now, step_now - 1, step_now + 1):
        if totp.at(candidate * 30) == code:
            matched = candidate
            break
    if matched is None:
        return False

    # Savepoint, not `db.rollback()`: failing to claim a step must not discard
    # whatever else the request's transaction is carrying.
    savepoint = db.begin_nested()
    db.add(MfaUsedStep(user_id=user_id, step=matched))
    try:
        db.flush()
    except IntegrityError:
        savepoint.rollback()
        return False
    savepoint.commit()
    return True


def verify_or_raise(
    db: Session,
    *,
    user_id: uuid.UUID,
    ciphertext: bytes | None,
    nonce: bytes | None,
    code: str,
    status_code: int = 401,
    wrong_code_message: str = "Invalid authentication code",
) -> None:
    """Shared guard used by every MFA entry point."""
    if ciphertext is None or nonce is None:
        raise AppError(400, "mfa_not_enabled", "MFA is not enabled")
    secret = decrypt_secret(ciphertext, nonce)
    if not verify_single_use(db, user_id=user_id, secret=secret, code=code):
        raise AppError(status_code, "unauthorized", wrong_code_message)


__all__ = ["REUSE_MESSAGE", "verify_or_raise", "verify_single_use"]
