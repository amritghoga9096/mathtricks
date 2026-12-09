"""Auth tables — DATABASE_SCHEMA.md §2.2 (identities), §2.3 (refresh
tokens), plus `auth_tokens` for email-verification / password-reset (Phase 4)."""

import uuid as uuid_lib
from datetime import datetime

from sqlalchemy import TIMESTAMP, BigInteger, Index, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.ids import uuid7
from app.db.base import Base


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid7
    )
    user_id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )
    family_id: Mapped[uuid_lib.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    token_hash: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True), nullable=True
    )
    device_info: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()")
    )

    __table_args__ = (
        Index("ix_refresh_tokens_family_id", "family_id"),
        Index(
            "ix_refresh_tokens_active",
            "family_id",
            postgresql_where=text("used_at IS NULL AND revoked_at IS NULL"),
        ),
    )


class UserIdentity(Base):
    __tablename__ = "user_identities"

    id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid7
    )
    user_id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(Text, nullable=False)
    provider_subject: Mapped[str] = mapped_column(Text, nullable=False)
    provider_email: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_claims: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()")
    )

    __table_args__ = (
        Index(
            "uq_user_identities_provider_subject",
            "provider",
            "provider_subject",
            unique=True,
        ),
    )


class AuthToken(Base):
    """Single-purpose single-use tokens: email verification, password reset."""

    __tablename__ = "auth_tokens"

    id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid7
    )
    user_id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    token_hash: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    # Which tenant this token is for (D-096). Without it `accept_invite` had to
    # guess from the user's pending memberships and, with two live invitations,
    # joined the wrong organization. Not a polymorphic FK: only org_invite
    # tokens set it, and NULL means "not tenant-scoped" (verify-email, reset).
    organization_id: Mapped[uuid_lib.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    expires_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()")
    )

    __table_args__ = (Index("ix_auth_tokens_purpose", "purpose"),)


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid7
    )
    key: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    scope: Mapped[str] = mapped_column(Text, nullable=False, default="platform")
    is_system: Mapped[bool] = mapped_column(nullable=False, default=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class Permission(Base):
    __tablename__ = "permissions"

    id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid7
    )
    key: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class RolePermission(Base):
    __tablename__ = "role_permissions"

    role_id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True
    )
    permission_id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True
    )


class UserRole(Base):
    __tablename__ = "user_roles"

    id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid7
    )
    user_id: Mapped[uuid_lib.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    role_id: Mapped[uuid_lib.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    organization_id: Mapped[uuid_lib.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )

    __table_args__ = (
        Index(
            "uq_user_roles_user_role_org",
            "user_id",
            "role_id",
            "organization_id",
            unique=True,
            postgresql_nulls_not_distinct=True,
        ),
        Index("ix_user_roles_user_id", "user_id"),
    )


class MfaUsedStep(Base):
    """TOTP time-steps already accepted for a user (Phase 21, D-101).

    A TOTP code stays valid for the whole step *and* `valid_window=1` lets the
    neighbouring steps through, so the same six digits authenticate for up to
    ~90 seconds. Nothing recorded that a step had been spent, so the same code
    (and the same `mfa_token`) minted a second, independent session family.

    One row per (user, step) is the database's answer: the primary key makes
    "claim this step" an INSERT that can only succeed once, exactly like the
    conditional UPDATEs in D-097/D-099. No counter, no in-process state — two
    web workers behind nginx must agree about what has been spent.

    Not tenant-scoped: MFA belongs to an account, and the check runs before any
    tenant is resolved, so there is no organization to bind to.
    """

    __tablename__ = "mfa_used_steps"

    user_id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True
    )
    # Time-step index (unix seconds // period), not a timestamp: the same code
    # is only ever accepted once, which is what a replay is.
    step: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()")
    )

    __table_args__ = (Index("ix_mfa_used_steps_created_at", "created_at"),)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid_lib.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid7
    )
    actor_user_id: Mapped[uuid_lib.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    actor_ip: Mapped[str | None] = mapped_column(Text, nullable=True)
    action: Mapped[str] = mapped_column(Text, nullable=False)
    entity_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    entity_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    before: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    after: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    request_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=text("now()")
    )

    __table_args__ = (
        Index("ix_audit_logs_actor", "actor_user_id", "created_at"),
        Index("ix_audit_logs_action", "action", "created_at"),
        Index("ix_audit_logs_entity", "entity_type", "entity_id"),
    )
