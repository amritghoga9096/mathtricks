"""Admin web sessions — HttpOnly cookie bound to a revocable session family.

Credential = signed JWT (typ=admin_web, 12h) in a cookie scoped to /admin.
The session family row enables instant revocation (logout, suspend) — the
same mechanism as API refresh families.
"""

import uuid
from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.ids import uuid7
from app.core.security import (
    AUDIENCE,
    ISSUER,
    create_mfa_pending_token,
    decode_token,
    generate_opaque_token,
    hash_opaque_token,
)
from app.db.models.user import User
from app.db.session import SessionLocal
from app.modules.auth import repositories as repo

ADMIN_COOKIE_NAME = "admin_session"
ADMIN_SESSION_HOURS = 12


def issue_admin_session(user: User) -> tuple[str, str]:
    """Create session family + cookie value. Returns (cookie_value, family_id)."""
    settings = get_settings()
    family_id = uuid7()
    db = SessionLocal()
    try:
        # Marker row: never issued to the client; enables revocation/active check.
        repo.create_refresh_token(
            db,
            user_id=user.id,
            family_id=family_id,
            token_hash=hash_opaque_token("admin-marker:" + generate_opaque_token()),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=ADMIN_SESSION_HOURS),
            device_info={"channel": "admin_web"},
        )
        db.commit()
    finally:
        db.close()

    now = datetime.now(timezone.utc)
    claims = {
        "sub": str(user.id),
        "sid": str(family_id),
        "typ": "admin_web",
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=ADMIN_SESSION_HOURS)).timestamp()),
    }
    cookie_value = jwt.encode(claims, settings.secret_key, algorithm="HS256")
    return cookie_value, str(family_id)


def revoke_admin_session(family_id: str) -> None:
    try:
        fam = uuid.UUID(family_id)
    except ValueError:
        return
    db = SessionLocal()
    try:
        repo.revoke_family(db, fam)
        db.commit()
    finally:
        db.close()


def resolve_admin_session(cookie_value: str) -> User:
    """Validate cookie → user (active, privileged, live family)."""
    claims = decode_token(cookie_value, expected_type="admin_web")
    try:
        user_id = uuid.UUID(claims["sub"])
        family_id = uuid.UUID(str(claims.get("sid")))
    except (KeyError, ValueError):
        raise AppError(401, "unauthorized", "Invalid session") from None

    db = SessionLocal()
    try:
        # D-140: the admin cookie is resolved before any tenant exists, for the
        # same reason as `get_current_user`. Without this the admin UI bounced
        # a freshly logged-in admin straight back to the login form.
        from app.db.rls import identity_scope

        with identity_scope(db):
            user = repo.get_user_by_id(db, user_id)
            if user is None or user.status != "active" or user.deleted_at is not None:
                raise AppError(401, "unauthorized", "Invalid session")
            if not repo.family_has_active_token(db, family_id, user.id):
                raise AppError(401, "unauthorized", "Session revoked")
            # Admin-aware set: platform rows plus org-scoped privileged roles
            # (D-068). Enforcement of *what* they may do stays tenant-scoped in
            # `require_admin_permission`; this only decides who holds a session
            # -- and it reads `user_roles`, so it belongs inside this window for
            # the same reason the lookup above does. Outside it the role set
            # came back empty and every admin was answered 403.
            roles = set(repo.get_admin_role_keys(db, user.id))
            if not roles.intersection(
                {
                    "platform_super_admin",
                    "platform_admin",
                    "org_owner",
                    "org_admin",
                    "teacher",
                    "manager",
                }
            ):
                raise AppError(403, "forbidden", "Not an admin account")
        # Detach: load plain attribute state before closing session
        db.expunge(user)
        return user
    finally:
        db.close()


def verify_mfa_and_issue(db: Session, user: User, code: str) -> tuple[str, str]:
    """Verify TOTP for an admin mid-login, then issue the session cookie.

    Takes the caller's session (Phase 21): the step claim has to commit
    together with the session, and a second `SessionLocal` here would be a
    second transaction that can outlive or precede the one that matters.
    """
    from app.modules.auth import mfa as mfa_guard

    if not user.mfa_enabled or user.mfa_secret_ciphertext is None:
        raise AppError(400, "mfa_not_enabled", "MFA is not enabled")
    mfa_guard.verify_or_raise(
        db,
        user_id=user.id,
        ciphertext=user.mfa_secret_ciphertext,
        nonce=user.mfa_secret_nonce,
        code=code,
        wrong_code_message="Invalid email or password",
    )
    # The step claim must be durable *before* the session exists. This route
    # never commits its request session (`issue_admin_session` opens its own),
    # so without this the claim would be rolled back on close and the code
    # would stay replayable — a fix that passes a single-process test and does
    # nothing in production.
    db.commit()
    return issue_admin_session(user)


__all__ = [
    "ADMIN_COOKIE_NAME",
    "create_mfa_pending_token",
    "decode_token",
    "issue_admin_session",
    "revoke_admin_session",
    "resolve_admin_session",
    "verify_mfa_and_issue",
]
