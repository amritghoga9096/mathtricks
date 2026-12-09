"""Phase 27 (D-124): one TOTP code was accepted by more than one MFA operation.

`auth/mfa.py` exists because D-101 found that a code could be replayed to mint
session after session, and it says so in its own docstring:

    "Both now go through this module so no path can drift back into accepting a
     spent code. There is exactly one implementation on purpose: the second copy
     is how the first one gets forgotten."

Two paths were migrated — the API challenge and the admin website login.
`mfa_enable` and `mfa_disable` were not, and each calls
`pyotp.TOTP(secret).verify(code, valid_window=1)` directly. So the *login* code
became single-use while the *enrolment* codes did not, and a code is valid for
three 30-second steps:

    enable  with 535230  -> "Multi-factor authentication enabled"
    disable with 535230  -> "Multi-factor authentication disabled"

That is the worst pair to leave open. Disabling MFA is the one operation that
must cost more than a code, and a code seen over a shoulder at enrolment — or
left in a screenshot of the QR setup step — keeps working for 90 seconds on an
account that is being set up precisely because it needs protecting.
"""

import uuid

import pyotp
import pytest

from app.db.session import SessionLocal
from tests.conftest import requires_db

pytestmark = requires_db


def _user_with_mfa_setup(role: str = "org_admin"):
    """A user who has started MFA enrolment, plus their live secret."""
    from app.core.security import hash_password
    from app.modules.auth import repositories as auth_repo
    from app.modules.auth import service as auth_service
    from app.modules.auth.deps import RequestContext

    db = SessionLocal()
    try:
        email = f"mfa-{uuid.uuid4().hex[:10]}@example.com"
        user = auth_repo.create_user(
            db,
            email=email,
            password_hash=hash_password("Pass-1234"),
            display_name="MFA Person",
            email_verified=True,
        )
        db.commit()
        auth_repo.assign_role(db, user_id=user.id, role_key=role)
        db.commit()
        ctx = RequestContext(
            ip="127.0.0.1", request_id="test", user_agent="pytest", organization_id=None
        )
        setup = auth_service.mfa_setup(db, user, ctx)
        return user.id, setup["secret"], ctx
    finally:
        db.close()


def _enable(user_id, secret, ctx, code=None):
    from app.modules.auth import repositories as auth_repo
    from app.modules.auth import service as auth_service

    db = SessionLocal()
    try:
        user = auth_repo.get_user_by_id(db, user_id)
        return auth_service.mfa_enable(
            db, user, code or pyotp.TOTP(secret).now(), ctx
        )
    finally:
        db.close()


def _disable(user_id, secret, ctx, code=None):
    from app.modules.auth import repositories as auth_repo
    from app.modules.auth import service as auth_service

    db = SessionLocal()
    try:
        user = auth_repo.get_user_by_id(db, user_id)
        return auth_service.mfa_disable(
            db, user, code or pyotp.TOTP(secret).now(), ctx
        )
    finally:
        db.close()


def test_a_code_cannot_disable_what_it_just_enabled():
    """The pair from the finding: same 30-second step, two operations."""
    user_id, secret, ctx = _user_with_mfa_setup()
    code = pyotp.TOTP(secret).now()

    _enable(user_id, secret, ctx, code=code)

    with pytest.raises(Exception) as exc:
        _disable(user_id, secret, ctx, code=code)
    assert "invalid" in str(exc.value).lower()

    from app.modules.auth import repositories as auth_repo

    db = SessionLocal()
    try:
        assert auth_repo.get_user_by_id(db, user_id).mfa_enabled is True, (
            "the enrolment code was replayed to switch MFA off"
        )
    finally:
        db.close()


def test_disabling_mfa_costs_a_fresh_code():
    """Not "refuse everything": the next step's code must still work."""
    user_id, secret, ctx = _user_with_mfa_setup()
    _enable(user_id, secret, ctx)

    # The step just spent cannot disable it...
    with pytest.raises(Exception):
        _disable(user_id, secret, ctx, code=pyotp.TOTP(secret).now())

    # ...but the following step can, which is what a real user does: they finish
    # enrolling, then change their mind and disable a minute later.
    later = pyotp.TOTP(secret).at((int(__import__("time").time()) // 30 + 1) * 30)
    _disable(user_id, secret, ctx, code=later)

    from app.modules.auth import repositories as auth_repo

    db = SessionLocal()
    try:
        assert auth_repo.get_user_by_id(db, user_id).mfa_enabled is False
    finally:
        db.close()


def test_a_code_cannot_enable_twice():
    """Idempotence is not the issue — a second *accepted* code is a replay."""
    user_id, secret, ctx = _user_with_mfa_setup()
    code = pyotp.TOTP(secret).now()
    _enable(user_id, secret, ctx, code=code)

    with pytest.raises(Exception):
        _enable(user_id, secret, ctx, code=code)


def test_a_wrong_code_is_still_rejected():
    """The guard must not have replaced verification with bookkeeping."""
    user_id, secret, ctx = _user_with_mfa_setup()
    with pytest.raises(Exception) as exc:
        _enable(user_id, secret, ctx, code="000000")
    assert "invalid" in str(exc.value).lower()
