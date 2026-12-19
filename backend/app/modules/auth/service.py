"""Authentication business logic.

Rules enforced here (never in route handlers):
- Argon2id password checks with timing-similar dummy verify on unknown emails
- rotating refresh tokens with reuse detection (single-use, family revocation)
- privileged roles MUST use the admin login flow (MFA path)
- email enumeration guards on register-adjacent flows
- audit entries for every security-relevant event (own transaction)
"""

import logging
import uuid
from datetime import datetime, timedelta, timezone

import pyotp
from sqlalchemy.orm import Session

from app.core import ratelimit
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.ids import uuid7
from app.core.security import (
    create_access_token,
    create_mfa_pending_token,
    decrypt_secret,
    encrypt_secret,
    generate_opaque_token,
    hash_opaque_token,
    hash_password,
    verify_password,
)
from app.db.rls import identity_scope
from app.modules.audit.service import write_audit
from app.modules.auth import mfa as mfa_guard
from app.modules.auth import repositories as repo
from app.modules.auth.deps import PRIVILEGED_ROLES, RequestContext, user_out
from app.modules.auth.google import verify_google_id_token
from app.modules.email import outbox
from app.modules.site.branding import branding_name

logger = logging.getLogger("app.auth")

_dummy_hash: str | None = None


def _timing_dummy_verify(password: str) -> None:
    """Burn similar CPU when the email does not exist (anti-enumeration)."""
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = hash_password("dummy-password-timing-equalizer")
    verify_password(_dummy_hash, password)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _verify_body(settings, raw: str) -> str:
    return (
        f"Welcome to {branding_name()}!\n\n"
        f"Verify your email address:\n{settings.public_site_url}/verify-email?token={raw}\n\n"
        "This link expires in 24 hours. If you did not sign up, ignore this email."
    )


def _reset_body(settings, raw: str) -> str:
    return (
        f"We received a request to reset your {branding_name()} password.\n\n"
        f"Choose a new password:\n{settings.public_site_url}/reset-password?token={raw}\n\n"
        "This link expires in 1 hour and can be used once. "
        "If you did not ask for this, you can ignore this email — "
        "your password will not change."
    )


def _issue_tokens(db: Session, user, ctx: RequestContext) -> dict:
    settings = get_settings()
    family_id = uuid7()
    raw_refresh = generate_opaque_token()
    repo.create_refresh_token(
        db,
        user_id=user.id,
        family_id=family_id,
        token_hash=hash_opaque_token(raw_refresh),
        expires_at=_now() + timedelta(days=settings.refresh_token_expire_days),
        device_info=ctx.device_info,
    )
    access = create_access_token(str(user.id), str(family_id))
    db.commit()
    return {
        "access_token": access,
        "refresh_token": raw_refresh,
        "token_type": "bearer",
        "expires_in": settings.access_token_expire_minutes * 60,
        "user": user_out(db, user),
    }


# --- registration & verification -------------------------------------------


def register(db: Session, data: dict, ctx: RequestContext) -> dict:
    # D-140: an email-uniqueness check is a cross-tenant read by definition --
    # an address already used in any school is still taken for the new signup.
    with identity_scope(db):
        existing = repo.get_user_by_email(db, data["email"])
    if existing is not None:
        raise AppError(409, "email_exists", "An account with this email already exists")
    user = repo.create_user(
        db,
        email=data["email"],
        password_hash=hash_password(data["password"]),
        display_name=data["display_name"],
    )
    repo.assign_role(db, user_id=user.id, role_key="student")
    settings = get_settings()
    raw = generate_opaque_token()
    repo.create_auth_token(
        db,
        user_id=user.id,
        purpose="email_verify",
        token_hash=hash_opaque_token(raw),
        expires_at=_now() + timedelta(hours=24),
    )
    # Enqueued in the same transaction as the token: the mail and the row
    # that makes its link valid commit together (D-063).
    outbox.enqueue(
        db,
        to=user.email,
        subject=f"Verify your {branding_name()} account",
        body=_verify_body(settings, raw),
        template_key="email_verify",
    )
    db.commit()
    write_audit(
        action="auth.register",
        actor_user_id=str(user.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="user",
        entity_id=str(user.id),
    )
    return {"message": "Registration successful. Please verify your email."}


def verify_email(db: Session, token: str, ctx: RequestContext) -> dict:
    # D-140: the token names the user; no tenant is known yet (the visitor may
    # be confirming from a phone with no session at all), so these reads are
    # pre-authentication by construction. No transaction is committed inside the
    # scope, so the widen cannot survive it.
    with identity_scope(db):
        return _verify_email(db, token, ctx)


def _verify_email(db: Session, token: str, ctx: RequestContext) -> dict:
    row = repo.get_auth_token(db, hash_opaque_token(token), "email_verify")
    if row is None or not repo.consume_auth_token(db, row):
        raise AppError(400, "invalid_token", "This verification link is invalid or expired")
    user = repo.get_user_by_id(db, row.user_id)
    if user is None:
        raise AppError(400, "invalid_token", "This verification link is invalid or expired")
    if user.email_verified_at is None:
        repo.set_email_verified(db, user)
    db.commit()
    write_audit(
        action="auth.verify_email",
        actor_user_id=str(user.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="user",
        entity_id=str(user.id),
    )
    return {"message": "Email verified successfully"}


def resend_verification(db: Session, email: str, ctx: RequestContext) -> dict:
    with identity_scope(db):
        return _resend_verification(db, email, ctx)


def _resend_verification(db: Session, email: str, ctx: RequestContext) -> dict:
    user = repo.get_user_by_email(db, email)
    if user is not None and user.email_verified_at is None and user.status == "active":
        settings = get_settings()
        raw = generate_opaque_token()
        repo.create_auth_token(
            db,
            user_id=user.id,
            purpose="email_verify",
            token_hash=hash_opaque_token(raw),
            expires_at=_now() + timedelta(hours=24),
        )
        outbox.enqueue(
            db,
            to=user.email,
            subject=f"Verify your {branding_name()} account",
            body=_verify_body(settings, raw),
            template_key="email_verify",
        )
        db.commit()
    # Identical response whether or not the account exists (no enumeration).
    return {"message": "If the account exists, a verification email was sent"}


# --- login / tokens ----------------------------------------------------------


def _load_role_keys(db: Session, user) -> set[str]:
    """Roles held in *any* tenant — used only where no tenant is known yet.

    Admin login happens before a request has an organization, so asking
    "is this person privileged somewhere?" must not be tenant-scoped or an
    `org_owner` could never reach the admin surface (D-068).
    """
    return set(repo.get_admin_role_keys(db, user.id))


def login(db: Session, data: dict, ctx: RequestContext) -> dict:
    """Authenticate an app user.

    D-140: the body runs inside `identity_scope`, not just the identity lookup.
    The scope has to outlive the lookup because the row it returns is *expired*
    by the next query otherwise -- the GUC is gone, the policy narrows again, and
    the loaded `User` fails re-validation with `ObjectDeletedError`. Covering the
    whole flow keeps the exemption in one named place with one entry and one
    exit, instead of a window that closes halfway through the work.
    """
    with identity_scope(db):
        return _login(db, data, ctx)


def _login(db: Session, data: dict, ctx: RequestContext) -> dict:
    user = repo.get_user_by_email(db, data["email"])
    if user is None:
        _timing_dummy_verify(data["password"])
        write_audit(
            action="auth.login_failed",
            actor_ip=ctx.ip,
            request_id=ctx.request_id,
            after={"email": data["email"]},
        )
        raise AppError(401, "unauthorized", "Invalid email or password")
    if not verify_password(user.password_hash or "", data["password"]):
        write_audit(
            action="auth.login_failed",
            actor_user_id=str(user.id),
            actor_ip=ctx.ip,
            request_id=ctx.request_id,
        )
        raise AppError(401, "unauthorized", "Invalid email or password")
    if user.status != "active" or user.deleted_at is not None:
        raise AppError(403, "account_disabled", "This account is not active")
    roles = _load_role_keys(db, user)
    if roles.intersection(PRIVILEGED_ROLES):
        # Privileged accounts must go through the MFA-capable admin flow.
        raise AppError(
            403,
            "admin_login_required",
            "Privileged accounts must sign in through the admin login",
        )
    tokens = _issue_tokens(db, user, ctx)
    write_audit(
        action="auth.login",
        actor_user_id=str(user.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
    )
    return tokens


def admin_login(db: Session, data: dict, ctx: RequestContext) -> dict:
    """Administrator sign-in.

    D-140: same pre-authentication window as `login` above -- the scope covers
    the whole flow, not just the lookup, or the row is expired out from under the
    rest of the body.
    """
    with identity_scope(db):
        return _admin_login(db, data, ctx)


def _admin_login(db: Session, data: dict, ctx: RequestContext) -> dict:
    user = repo.get_user_by_email(db, data["email"])
    if user is None:
        _timing_dummy_verify(data["password"])
        write_audit(
            action="auth.admin_login_failed",
            actor_ip=ctx.ip,
            request_id=ctx.request_id,
            after={"email": data["email"]},
        )
        raise AppError(401, "unauthorized", "Invalid email or password")
    if not verify_password(user.password_hash or "", data["password"]):
        write_audit(
            action="auth.admin_login_failed",
            actor_user_id=str(user.id),
            actor_ip=ctx.ip,
            request_id=ctx.request_id,
        )
        raise AppError(401, "unauthorized", "Invalid email or password")
    if user.status != "active" or user.deleted_at is not None:
        raise AppError(403, "account_disabled", "This account is not active")
    roles = _load_role_keys(db, user)
    if not roles.intersection(PRIVILEGED_ROLES):
        raise AppError(403, "not_privileged", "This account cannot use the admin login")
    settings = get_settings()
    if user.mfa_enabled:
        mfa_token = create_mfa_pending_token(str(user.id))
        write_audit(
            action="auth.admin_login_mfa_required",
            actor_user_id=str(user.id),
            actor_ip=ctx.ip,
            request_id=ctx.request_id,
        )
        return {"mfa_required": True, "mfa_token": mfa_token}
    if settings.require_admin_mfa:
        raise AppError(
            403,
            "mfa_required",
            "Multi-factor authentication must be enabled for this account",
        )
    tokens = _issue_tokens(db, user, ctx)
    write_audit(
        action="auth.admin_login",
        actor_user_id=str(user.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
    )
    return tokens


def mfa_challenge(db: Session, data: dict, ctx: RequestContext) -> dict:
    from app.core.security import decode_token

    claims = decode_token(data["mfa_token"], expected_type="mfa_pending")
    user = repo.get_user_by_id(db, uuid.UUID(claims["sub"]))
    if (
        user is None
        or user.status != "active"
        or not user.mfa_enabled
        or user.mfa_secret_ciphertext is None
    ):
        raise AppError(401, "unauthorized", "Invalid or expired token")
    roles = _load_role_keys(db, user)
    if not roles.intersection(PRIVILEGED_ROLES):
        raise AppError(403, "not_privileged", "This account cannot use the admin login")
    secret = decrypt_secret(user.mfa_secret_ciphertext, user.mfa_secret_nonce)

    # Single-use (D-101): the code is spent here, so a replay of the same
    # digits — or of the same 5-minute `mfa_token` — cannot mint a second
    # session family.
    if not mfa_guard.verify_single_use(db, user_id=user.id, secret=secret, code=data["code"]):
        write_audit(
            action="auth.mfa_failed",
            actor_user_id=str(user.id),
            actor_ip=ctx.ip,
            request_id=ctx.request_id,
        )
        raise AppError(401, "unauthorized", "Invalid email or password")
    tokens = _issue_tokens(db, user, ctx)
    write_audit(
        action="auth.admin_login",
        actor_user_id=str(user.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
    )
    return tokens


def refresh(db: Session, raw_token: str, ctx: RequestContext) -> dict:
    token = repo.get_refresh_by_hash(db, hash_opaque_token(raw_token))
    if token is None:
        raise AppError(401, "unauthorized", "Invalid or expired token")
    if token.used_at is not None or token.revoked_at is not None:
        # REUSE DETECTED — revoke the whole family immediately.
        repo.revoke_family(db, token.family_id)
        db.commit()
        write_audit(
            action="auth.refresh_reuse_detected",
            actor_user_id=str(token.user_id),
            actor_ip=ctx.ip,
            request_id=ctx.request_id,
            entity_type="session",
            entity_id=str(token.family_id),
        )
        raise AppError(401, "unauthorized", "Invalid or expired token")
    if token.expires_at <= _now():
        repo.revoke_family(db, token.family_id)
        db.commit()
        raise AppError(401, "unauthorized", "Invalid or expired token")
    user = repo.get_user_by_id(db, token.user_id)
    if user is None or user.status != "active" or user.deleted_at is not None:
        repo.revoke_family(db, token.family_id)
        db.commit()
        raise AppError(401, "unauthorized", "Invalid or expired token")

    # Rotate: consume old, issue new in the SAME family. The claim must be
    # atomic (D-099) — if another request won the race, this one is a replay.
    if not repo.consume_refresh_token(db, token):
        repo.revoke_family(db, token.family_id)
        db.commit()
        raise AppError(401, "unauthorized", "Invalid or expired token")
    settings = get_settings()
    new_raw = generate_opaque_token()
    repo.create_refresh_token(
        db,
        user_id=user.id,
        family_id=token.family_id,
        token_hash=hash_opaque_token(new_raw),
        expires_at=_now() + timedelta(days=settings.refresh_token_expire_days),
        device_info=ctx.device_info,
    )
    access = create_access_token(str(user.id), str(token.family_id))
    db.commit()
    return {
        "access_token": access,
        "refresh_token": new_raw,
        "token_type": "bearer",
        "expires_in": settings.access_token_expire_minutes * 60,
        "user": user_out(db, user),
    }


def logout(db: Session, raw_token: str, ctx: RequestContext) -> dict:
    token = repo.get_refresh_by_hash(db, hash_opaque_token(raw_token))
    if token is not None:
        repo.revoke_family(db, token.family_id)
        db.commit()
        write_audit(
            action="auth.logout",
            actor_user_id=str(token.user_id),
            actor_ip=ctx.ip,
            request_id=ctx.request_id,
            entity_type="session",
            entity_id=str(token.family_id),
        )
    return {"message": "Logged out"}


def logout_all(db: Session, user, ctx: RequestContext) -> dict:
    repo.revoke_all_for_user(db, user.id)
    db.commit()
    write_audit(
        action="auth.logout_all",
        actor_user_id=str(user.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
    )
    return {"message": "Logged out from all devices"}


def list_sessions(db: Session, user) -> list[dict]:
    sessions = repo.list_sessions(db, user.id)
    return [
        {
            "family_id": s["family_id"],
            "created_at": s["created_at"].isoformat(),
            "last_activity": s["last_activity"].isoformat(),
            "device_info": s["device_info"],
            "active": s["active"],
        }
        for s in sessions
    ]


def revoke_session(db: Session, user, family_id: str, ctx: RequestContext) -> dict:
    try:
        fam = uuid.UUID(family_id)
    except ValueError:
        raise AppError(404, "not_found", "Session not found") from None
    if not repo.family_belongs_to_user(db, fam, user.id):
        raise AppError(404, "not_found", "Session not found")
    repo.revoke_family(db, fam)
    db.commit()
    write_audit(
        action="auth.session_revoked",
        actor_user_id=str(user.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
        entity_type="session",
        entity_id=family_id,
    )
    return {"message": "Session revoked"}


# --- password reset ----------------------------------------------------------


def forgot_password(db: Session, email: str, ctx: RequestContext) -> dict:
    with identity_scope(db):
        return _forgot_password(db, email, ctx)


def _forgot_password(db: Session, email: str, ctx: RequestContext) -> dict:
    user = repo.get_user_by_email(db, email)
    if user is not None and user.status == "active" and user.deleted_at is None:
        settings = get_settings()
        raw = generate_opaque_token()
        repo.create_auth_token(
            db,
            user_id=user.id,
            purpose="password_reset",
            token_hash=hash_opaque_token(raw),
            expires_at=_now() + timedelta(hours=1),
        )
        outbox.enqueue(
            db,
            to=user.email,
            subject=f"Reset your {branding_name()} password",
            body=_reset_body(settings, raw),
            template_key="password_reset",
        )
        db.commit()
        write_audit(
            action="auth.password_reset_requested",
            actor_user_id=str(user.id),
            actor_ip=ctx.ip,
            request_id=ctx.request_id,
        )
    return {"message": "If the account exists, a reset email was sent"}


def reset_password(db: Session, token: str, new_password: str, ctx: RequestContext) -> dict:
    # D-140: same shape as `verify_email` -- token in, user out, no session yet.
    with identity_scope(db):
        return _reset_password(db, token, new_password, ctx)


def _reset_password(db: Session, token: str, new_password: str, ctx: RequestContext) -> dict:
    row = repo.get_auth_token(db, hash_opaque_token(token), "password_reset")
    if row is None or not repo.consume_auth_token(db, row):
        raise AppError(400, "invalid_token", "This reset link is invalid or expired")
    user = repo.get_user_by_id(db, row.user_id)
    if user is None or user.status != "active":
        raise AppError(400, "invalid_token", "This reset link is invalid or expired")
    repo.set_password_hash(db, user, hash_password(new_password))
    # Spend every other outstanding reset link too (D-104). Only the presented
    # token was consumed before, so a second link from the same mailbox — one
    # already in an attacker's hands — still worked after the owner had
    # recovered the account, and could set the password straight back.
    repo.consume_auth_tokens_for_purpose(db, user.id, "password_reset")
    repo.revoke_all_for_user(db, user.id)  # kill all sessions on reset
    db.commit()
    # D-127: a completed reset proves control of the mailbox, which is stronger
    # evidence than the password it just replaced. So it is also the one event
    # that clears a login lockout -- otherwise the documented recovery path
    # ("unlock via verified email") leaves the owner locked out of the account
    # they just proved they own, and the lockout is a free denial of service.
    #
    # Keyed by the account, not by the address: one user's reset must never
    # clear another user's budget (see tests/test_lockout_recovery.py).
    ratelimit.clear(str(user.email))
    write_audit(
        action="auth.password_reset_completed",
        actor_user_id=str(user.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
    )
    return {"message": "Password updated. Please sign in again."}


# --- Google sign-in ----------------------------------------------------------


def google_login(db: Session, id_token: str, ctx: RequestContext) -> dict:
    # D-140: identity + email lookup run before any tenant is known.
    with identity_scope(db):
        return _google_login(db, id_token, ctx)


def _google_login(db: Session, id_token: str, ctx: RequestContext) -> dict:
    claims = verify_google_id_token(id_token)
    subject = claims["sub"]
    email = claims["email"].lower()
    identity = repo.get_identity(db, "google", subject)
    if identity is not None:
        user = repo.get_user_by_id(db, identity.user_id)
        if user is None or user.status != "active":
            raise AppError(401, "unauthorized", "Invalid email or password")
    else:
        user = repo.get_user_by_email(db, email)
        if user is not None:
            if user.email_verified_at is None:
                # Don't silently take over an unverified password account.
                raise AppError(
                    409,
                    "email_exists",
                    "An account with this email already exists",
                )
            if user.status != "active":
                raise AppError(403, "account_disabled", "This account is not active")
            repo.create_identity(
                db,
                user_id=user.id,
                provider="google",
                subject=subject,
                provider_email=email,
                raw_claims={"sub": subject},
            )
        else:
            user = repo.create_user(
                db,
                email=email,
                password_hash=None,
                display_name=claims.get("name") or email.split("@")[0],
                email_verified=bool(claims.get("email_verified", True)),
            )
            repo.assign_role(db, user_id=user.id, role_key="student")
            repo.create_identity(
                db,
                user_id=user.id,
                provider="google",
                subject=subject,
                provider_email=email,
                raw_claims={"sub": subject},
            )
        db.commit()
    tokens = _issue_tokens(db, user, ctx)
    write_audit(
        action="auth.google_login",
        actor_user_id=str(user.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
    )
    return tokens


# --- MFA (TOTP) --------------------------------------------------------------


def mfa_setup(db: Session, user, ctx: RequestContext) -> dict:
    roles = _load_role_keys(db, user)
    if not roles.intersection(PRIVILEGED_ROLES):
        raise AppError(403, "forbidden", "Insufficient permissions")
    # D-142: refuse to mint a secret over a live one. `set_mfa_pending` writes
    # the new secret and sets `mfa_enabled = False`, so calling setup again on an
    # enrolled account silently downgraded it to unenrolled -- and with
    # REQUIRE_ADMIN_MFA on, that is a lockout the account owner can trigger with
    # one request. Re-enrolling has to cost the current factor first.
    if user.mfa_enabled and user.mfa_secret_ciphertext is not None:
        raise AppError(
            409,
            "mfa_already_enabled",
            "Multi-factor authentication is already enabled; disable it first",
        )
    secret = pyotp.random_base32()
    ciphertext, nonce = encrypt_secret(secret)
    repo.set_mfa_pending(db, user, ciphertext, nonce)
    db.commit()
    totp = pyotp.TOTP(secret)
    return {
        "secret": secret,
        "provisioning_uri": totp.provisioning_uri(name=user.email, issuer_name=branding_name()),
    }


def mfa_enable(db: Session, user, code: str, ctx: RequestContext) -> dict:
    if user.mfa_secret_ciphertext is None:
        raise AppError(400, "mfa_not_setup", "MFA setup has not been started")
    # D-124: through the single-use guard, not a bare `pyotp.verify`. A code
    # that enrols must not still be valid for the next operation on the account.
    mfa_guard.verify_or_raise(
        db,
        user_id=user.id,
        ciphertext=user.mfa_secret_ciphertext,
        nonce=user.mfa_secret_nonce,
        code=code,
        status_code=400,
    )
    repo.set_mfa_enabled(db, user, True)
    db.commit()
    write_audit(
        action="auth.mfa_enabled",
        actor_user_id=str(user.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
    )
    return {"message": "Multi-factor authentication enabled"}


def mfa_disable(db: Session, user, code: str, ctx: RequestContext) -> dict:
    if not user.mfa_enabled or user.mfa_secret_ciphertext is None:
        raise AppError(400, "mfa_not_enabled", "MFA is not enabled")
    # D-124: single-use here matters most -- disabling is the operation an
    # attacker who glimpsed a code wants, and it must cost a fresh one.
    mfa_guard.verify_or_raise(
        db,
        user_id=user.id,
        ciphertext=user.mfa_secret_ciphertext,
        nonce=user.mfa_secret_nonce,
        code=code,
        status_code=400,
    )
    repo.set_mfa_enabled(db, user, False)
    db.commit()
    write_audit(
        action="auth.mfa_disabled",
        actor_user_id=str(user.id),
        actor_ip=ctx.ip,
        request_id=ctx.request_id,
    )
    return {"message": "Multi-factor authentication disabled"}
