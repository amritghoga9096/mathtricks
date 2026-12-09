"""Auth data access — SQLAlchemy queries only (no business rules)."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.core.ids import uuid7
from app.db.models.auth import (
    AuthToken,
    Permission,
    RefreshToken,
    Role,
    RolePermission,
    UserIdentity,
    UserRole,
)
from app.db.models.user import User


def _now() -> datetime:
    return datetime.now(timezone.utc)


# --- users ---

def get_user_by_email(db: Session, email: str) -> User | None:
    return db.execute(
        select(User).where(func.lower(User.email) == email.lower())
    ).scalar_one_or_none()


def get_user_by_id(db: Session, user_id: uuid.UUID) -> User | None:
    return db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()


def create_user(
    db: Session,
    *,
    email: str,
    password_hash: str | None,
    display_name: str,
    email_verified: bool = False,
) -> User:
    user = User(
        id=uuid7(),
        email=email.lower(),
        password_hash=password_hash,
        display_name=display_name,
        email_verified_at=_now() if email_verified else None,
    )
    db.add(user)
    db.flush()
    return user


def set_email_verified(db: Session, user: User) -> None:
    user.email_verified_at = _now()


def set_password_hash(db: Session, user: User, password_hash: str) -> None:
    user.password_hash = password_hash


# --- identities ---

def get_identity(db: Session, provider: str, subject: str) -> UserIdentity | None:
    return db.execute(
        select(UserIdentity).where(
            UserIdentity.provider == provider,
            UserIdentity.provider_subject == subject,
        )
    ).scalar_one_or_none()


def create_identity(
    db: Session,
    *,
    user_id: uuid.UUID,
    provider: str,
    subject: str,
    provider_email: str | None,
    raw_claims: dict | None,
) -> UserIdentity:
    identity = UserIdentity(
        id=uuid7(),
        user_id=user_id,
        provider=provider,
        provider_subject=subject,
        provider_email=provider_email,
        raw_claims=raw_claims,
    )
    db.add(identity)
    db.flush()
    return identity


# --- roles / permissions ---

def get_role_by_key(db: Session, key: str) -> Role | None:
    return db.execute(select(Role).where(Role.key == key)).scalar_one_or_none()


def get_user_role_keys(
    db: Session,
    user_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
) -> list[str]:
    """Role keys that apply in [organization_id] (Phase 17, D-068).

    Platform grants (`user_roles.organization_id IS NULL`) always apply;
    a tenant grant applies only inside that tenant. Passing
    `organization_id=None` therefore yields the platform-only view — which
    is exactly what an un-tenanted request must be limited to, so an
    `org_owner` row can never satisfy a platform-scoped check.
    """
    stmt = (
        select(Role.key)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_id)
        .where(
            UserRole.organization_id.is_(None)
            if organization_id is None
            else or_(
                UserRole.organization_id.is_(None),
                UserRole.organization_id == organization_id,
            )
        )
    )
    return [r[0] for r in db.execute(stmt).all()]


def get_user_permission_keys(
    db: Session,
    user_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
) -> list[str]:
    """Effective permissions in [organization_id] — same scoping rule as above."""
    stmt = (
        select(Permission.key)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .join(UserRole, UserRole.role_id == RolePermission.role_id)
        .where(UserRole.user_id == user_id)
        .where(
            UserRole.organization_id.is_(None)
            if organization_id is None
            else or_(
                UserRole.organization_id.is_(None),
                UserRole.organization_id == organization_id,
            )
        )
    )
    return sorted({r[0] for r in db.execute(stmt).all()})


def get_all_user_role_keys(db: Session, user_id: uuid.UUID) -> list[str]:
    """Every role the user holds, in any tenant (Phase 17, D-068).

    Needed where the tenant is not yet known — at login, before any request
    state exists. It answers "is this account privileged *somewhere*", which
    is exactly the admin-login question; it is never used to authorise an
    action inside a tenant.
    """
    rows = db.execute(
        select(Role.key)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_id)
    ).all()
    return [r[0] for r in rows]


def get_admin_role_keys(db: Session, user_id: uuid.UUID) -> list[str]:
    """Roles that may open the admin surface (D-068).

    `user_roles` always carries `organization_id = NULL` for platform grants,
    so `get_user_role_keys(.., None)` answers "is this user platform staff".
    Org staff (`org_owner`/`org_admin`/`teacher`) hold an org-scoped row, so
    they are added from the membership side. Deliberately *not* a general
    permission source — enforcement stays tenant-scoped; this only decides
    who may reach a login form.
    """
    keys = set(get_user_role_keys(db, user_id, None))
    if get_user_organizations(db, user_id):
        keys |= {
            k for k in _org_scoped_role_keys(db, user_id) if k in PRIVILEGED_ORG_ROLES
        }
    return sorted(keys)


PRIVILEGED_ORG_ROLES = {"org_owner", "org_admin", "teacher", "manager"}


def _org_scoped_role_keys(db: Session, user_id: uuid.UUID) -> set[str]:
    rows = db.execute(
        select(Role.key)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(
            UserRole.user_id == user_id,
            UserRole.organization_id.is_not(None),
        )
    ).all()
    return {r[0] for r in rows}


def get_admin_organization(db: Session, user_id: uuid.UUID) -> uuid.UUID | None:
    """Tenant an admin page should act in: only when membership is unambiguous.

    Platform staff hold platform-scope grants (`organization_id IS NULL`) and
    usually belong to no org, so they stay platform-scoped. Someone with
    exactly one membership is treated as acting in it (a single-school
    teacher should not have to pick). Multiple memberships ⇒ platform view,
    which is the narrow one — the tenant switcher arrives with the UI.
    """
    memberships = get_user_organizations(db, user_id)
    return memberships[0] if len(memberships) == 1 else None


def get_user_organizations(db: Session, user_id: uuid.UUID) -> list[uuid.UUID]:
    """Tenants this user holds at least one role in (D-068 membership)."""
    rows = db.execute(
        select(UserRole.organization_id)
        .where(
            UserRole.user_id == user_id,
            UserRole.organization_id.is_not(None),
        )
        .distinct()
    ).all()
    return [r[0] for r in rows]


def assign_role(
    db: Session,
    *,
    user_id: uuid.UUID,
    role_key: str,
    organization_id: uuid.UUID | None = None,
) -> None:
    role = get_role_by_key(db, role_key)
    if role is None:
        raise ValueError(f"unknown role: {role_key}")
    existing = db.execute(
        select(UserRole).where(
            UserRole.user_id == user_id,
            UserRole.role_id == role.id,
            UserRole.organization_id == organization_id,
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(
            UserRole(
                id=uuid7(), user_id=user_id, role_id=role.id,
                organization_id=organization_id,
            )
        )
        db.flush()


# --- refresh tokens ---

def create_refresh_token(
    db: Session,
    *,
    user_id: uuid.UUID,
    family_id: uuid.UUID,
    token_hash: str,
    expires_at: datetime,
    device_info: dict | None,
) -> RefreshToken:
    token = RefreshToken(
        id=uuid7(),
        user_id=user_id,
        family_id=family_id,
        token_hash=token_hash,
        expires_at=expires_at,
        device_info=device_info,
    )
    db.add(token)
    db.flush()
    return token


def get_refresh_by_hash(db: Session, token_hash: str) -> RefreshToken | None:
    return db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    ).scalar_one_or_none()


def consume_refresh_token(db: Session, token: RefreshToken) -> bool:
    """Claim a refresh token for rotation. Returns False if already claimed.

    Was `token.used_at = now(); token.revoked_at = now()` with no guard — the
    same read-then-write shape as `consume_auth_token` had (D-097), and the
    caller (`service.refresh`) checked `used_at` in Python beforehand, so two
    concurrent requests both passed the check.

    Reproduced with two barrier-synchronised DB sessions: **both** returned a
    fresh token pair, so one stolen refresh token silently became two live
    sessions. Rotation is only a defence if the old token dies exactly once.

    The conditional UPDATE makes the database arbitrate: the second session
    blocks, re-evaluates after the first commits, updates zero rows.
    """
    result = db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.id == token.id,
            RefreshToken.used_at.is_(None),
            RefreshToken.revoked_at.is_(None),
        )
        .values(used_at=_now(), revoked_at=_now())
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        return False
    token.used_at = _now()
    token.revoked_at = token.used_at
    return True


def revoke_family(db: Session, family_id: uuid.UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=_now())
    )


def revoke_all_for_user(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=_now())
    )


def family_has_active_token(db: Session, family_id: uuid.UUID, user_id: uuid.UUID) -> bool:
    stmt = select(RefreshToken.id).where(
        RefreshToken.family_id == family_id,
        RefreshToken.user_id == user_id,
        RefreshToken.used_at.is_(None),
        RefreshToken.revoked_at.is_(None),
        RefreshToken.expires_at > _now(),
    ).limit(1)
    return db.execute(stmt).first() is not None


def list_sessions(db: Session, user_id: uuid.UUID) -> list[dict]:
    rows = db.execute(
        select(RefreshToken).where(RefreshToken.user_id == user_id)
    ).scalars().all()
    families: dict[uuid.UUID, dict] = {}
    for t in rows:
        fam = families.setdefault(
            t.family_id,
            {
                "family_id": str(t.family_id),
                "created_at": t.created_at,
                "last_activity": t.created_at,
                "device_info": t.device_info,
                "active": False,
            },
        )
        fam["last_activity"] = max(fam["last_activity"], t.created_at)
        if t.device_info:
            fam["device_info"] = t.device_info
        if t.used_at is None and t.revoked_at is None and t.expires_at > _now():
            fam["active"] = True
    return sorted(families.values(), key=lambda f: f["last_activity"], reverse=True)


def family_belongs_to_user(db: Session, family_id: uuid.UUID, user_id: uuid.UUID) -> bool:
    stmt = select(RefreshToken.id).where(
        RefreshToken.family_id == family_id, RefreshToken.user_id == user_id
    ).limit(1)
    return db.execute(stmt).first() is not None


# --- auth tokens (email verify / password reset) ---

def create_auth_token(
    db: Session,
    *,
    user_id: uuid.UUID,
    purpose: str,
    token_hash: str,
    expires_at: datetime,
    organization_id: uuid.UUID | None = None,
) -> AuthToken:
    row = AuthToken(
        id=uuid7(), user_id=user_id, purpose=purpose,
        token_hash=token_hash, expires_at=expires_at,
        organization_id=organization_id,
    )
    db.add(row)
    db.flush()
    return row


def get_auth_token(db: Session, token_hash: str, purpose: str) -> AuthToken | None:
    return db.execute(
        select(AuthToken).where(
            AuthToken.token_hash == token_hash, AuthToken.purpose == purpose
        )
    ).scalar_one_or_none()


def consume_auth_token(db: Session, token: AuthToken) -> bool:
    """Atomically single-use: returns False if already consumed.

    **This used to be a lie** (D-097). The old body checked `used_at` in Python
    and then set it, which is a read-then-write: two concurrent requests both
    saw NULL and both succeeded. Reproduced with two threads and one invite
    token — both accepted, both joined the org.

    Now the guard and the write are the same statement. A conditional UPDATE on
    `used_at IS NULL` blocks the second session on the row lock, re-evaluates
    the predicate after the first commits, and updates **zero rows** — which is
    what the caller is told. The Python check is kept only to avoid a pointless
    round trip for a token the caller already knows is spent.
    """
    if token.used_at is not None:
        return False
    if token.expires_at <= _now():
        return False
    result = db.execute(
        update(AuthToken)
        .where(
            AuthToken.id == token.id,
            AuthToken.used_at.is_(None),
            AuthToken.expires_at > _now(),
        )
        .values(used_at=_now())
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        return False
    token.used_at = _now()
    return True


def consume_auth_tokens_for_purpose(
    db: Session, user_id: uuid.UUID, purpose: str
) -> int:
    """Spend every live token of one purpose for a user. Returns how many.

    Used when a password actually changes (D-104): reset links are mailed out
    one per request, several can be outstanding at once, and a password reset
    is supposed to end the attacker's access to the account. Consuming only the
    token that was presented left the others alive, so a second link from the
    same mailbox — the one the attacker had already taken — still worked
    *after* the account owner had reset their password.

    Conditional on `used_at IS NULL`, like `consume_auth_token`: re-running it
    is harmless and a concurrently-consumed row is not double-counted.
    """
    result = db.execute(
        update(AuthToken)
        .where(
            AuthToken.user_id == user_id,
            AuthToken.purpose == purpose,
            AuthToken.used_at.is_(None),
        )
        .values(used_at=_now())
        .execution_options(synchronize_session=False)
    )
    return int(result.rowcount or 0)


# --- MFA ---

def set_mfa_secret(db: Session, user: User, ciphertext: bytes, nonce: bytes) -> None:
    user.mfa_secret_ciphertext = ciphertext
    user.mfa_secret_nonce = nonce


def set_mfa_pending(db: Session, user: User, ciphertext: bytes, nonce: bytes) -> None:
    """Store a new secret but require re-confirmation (enabled stays False)."""
    user.mfa_secret_ciphertext = ciphertext
    user.mfa_secret_nonce = nonce
    user.mfa_enabled = False


def set_mfa_enabled(db: Session, user: User, enabled: bool) -> None:
    user.mfa_enabled = enabled
    if not enabled:
        user.mfa_secret_ciphertext = None
        user.mfa_secret_nonce = None
