"""auth, RBAC, audit, MFA (Phase 4)

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-08
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# --- deterministic seed ids (idempotent inserts) ---
ROLES = {
    "platform_super_admin": "0a000000-0000-7000-8000-000000000001",
    "platform_admin": "0a000000-0000-7000-8000-000000000002",
    "org_owner": "0a000000-0000-7000-8000-000000000003",
    "org_admin": "0a000000-0000-7000-8000-000000000004",
    "teacher": "0a000000-0000-7000-8000-000000000005",
    "manager": "0a000000-0000-7000-8000-000000000006",
    "student": "0a000000-0000-7000-8000-000000000007",
}
PERMISSIONS = {
    "users.view": "0b000000-0000-7000-8000-000000000001",
    "users.manage": "0b000000-0000-7000-8000-000000000002",
    "content.manage": "0b000000-0000-7000-8000-000000000003",
    "rewards.configure": "0b000000-0000-7000-8000-000000000004",
    "monetization.manage": "0b000000-0000-7000-8000-000000000005",
    "cms.manage": "0b000000-0000-7000-8000-000000000006",
    "analytics.view": "0b000000-0000-7000-8000-000000000007",
    "settings.manage": "0b000000-0000-7000-8000-000000000008",
    "secrets.manage": "0b000000-0000-7000-8000-000000000009",
    "audit.view": "0b000000-0000-7000-8000-00000000000a",
    "org.manage": "0b000000-0000-7000-8000-00000000000b",
    "feature_flags.manage": "0b000000-0000-7000-8000-00000000000c",
    "notifications.manage": "0b000000-0000-7000-8000-00000000000d",
}
# (role, permission) pairs — row uuid = 0c000000-0000-7000-8000-000000{rr}{pp}
ALL_PERMS = list(PERMISSIONS)
ROLE_PERMS: dict[str, list[str]] = {
    "platform_super_admin": ALL_PERMS,
    "platform_admin": [p for p in ALL_PERMS if p != "secrets.manage"],
    "org_owner": ["users.view", "users.manage", "content.manage", "analytics.view", "org.manage"],
    "org_admin": ["users.view", "content.manage", "analytics.view"],
    "teacher": ["users.view", "content.manage"],
    "manager": ["users.view", "analytics.view"],
    "student": [],
}


def upgrade() -> None:
    op.create_table(
        "refresh_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("family_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token_hash", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("used_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("device_info", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("token_hash", name="refresh_tokens_token_hash_key"),
    )
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])
    op.create_index("ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"])
    op.create_index(
        "ix_refresh_tokens_active",
        "refresh_tokens",
        ["family_id"],
        postgresql_where=sa.text("used_at IS NULL AND revoked_at IS NULL"),
    )

    op.create_table(
        "user_identities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider", sa.Text(), nullable=False),
        sa.Column("provider_subject", sa.Text(), nullable=False),
        sa.Column("provider_email", sa.Text(), nullable=True),
        sa.Column("raw_claims", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "provider", "provider_subject", name="uq_user_identities_provider_subject"
        ),
    )
    op.create_index("ix_user_identities_user_id", "user_identities", ["user_id"])

    op.create_table(
        "auth_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("purpose", sa.Text(), nullable=False),
        sa.Column("token_hash", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("used_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("token_hash", name="auth_tokens_token_hash_key"),
    )
    op.create_index("ix_auth_tokens_user_id", "auth_tokens", ["user_id"])
    op.create_index("ix_auth_tokens_purpose", "auth_tokens", ["purpose"])

    op.create_table(
        "roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("key", sa.Text(), nullable=False, unique=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("scope", sa.Text(), nullable=False, server_default="platform"),
        sa.Column("is_system", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("description", sa.Text(), nullable=True),
    )

    op.create_table(
        "permissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("key", sa.Text(), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=True),
    )

    op.create_table(
        "role_permissions",
        sa.Column("role_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("permission_id", postgresql.UUID(as_uuid=True), primary_key=True),
    )

    op.create_table(
        "user_roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.UniqueConstraint(
            "user_id",
            "role_id",
            "organization_id",
            name="uq_user_roles_user_role_org",
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_index("ix_user_roles_user_id", "user_roles", ["user_id"])

    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_ip", sa.Text(), nullable=True),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("entity_type", sa.Text(), nullable=True),
        sa.Column("entity_id", sa.Text(), nullable=True),
        sa.Column("before", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("after", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("request_id", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_audit_logs_actor", "audit_logs", ["actor_user_id", "created_at"]
    )
    op.create_index("ix_audit_logs_action", "audit_logs", ["action", "created_at"])
    op.create_index("ix_audit_logs_entity", "audit_logs", ["entity_type", "entity_id"])

    # MFA columns on users (TOTP secret encrypted with AES-256-GCM)
    op.add_column(
        "users",
        sa.Column("mfa_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "users", sa.Column("mfa_secret_ciphertext", sa.LargeBinary(), nullable=True)
    )
    op.add_column(
        "users", sa.Column("mfa_secret_nonce", sa.LargeBinary(), nullable=True)
    )

    # --- idempotent seeds: roles ---
    for key, rid in ROLES.items():
        op.execute(
            sa.text(
                "INSERT INTO roles (id, key, name, scope, is_system) "
                f"VALUES ('{rid}', '{key}', :name, 'platform', true) "
                "ON CONFLICT DO NOTHING"
            ).bindparams(name=key.replace("_", " ").title())
        )

    # --- idempotent seeds: permissions ---
    for key, pid in PERMISSIONS.items():
        op.execute(
            sa.text(
                "INSERT INTO permissions (id, key) "
                f"VALUES ('{pid}', '{key}') ON CONFLICT DO NOTHING"
            )
        )

    # --- idempotent seeds: role_permissions ---
    for role_key, perms in ROLE_PERMS.items():
        for pkey in perms:
            op.execute(
                sa.text(
                    "INSERT INTO role_permissions (role_id, permission_id) "
                    f"VALUES ('{ROLES[role_key]}', '{PERMISSIONS[pkey]}') "
                    "ON CONFLICT DO NOTHING"
                )
            )


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("user_roles")
    op.drop_table("role_permissions")
    op.drop_table("permissions")
    op.drop_table("roles")
    op.drop_table("auth_tokens")
    op.drop_table("user_identities")
    op.drop_table("refresh_tokens")
    op.drop_column("users", "mfa_secret_nonce")
    op.drop_column("users", "mfa_secret_ciphertext")
    op.drop_column("users", "mfa_enabled")
