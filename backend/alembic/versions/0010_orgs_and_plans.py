"""org membership + subscription plans (Phase 17, D-068 §3–4)

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-08

DATABASE_SCHEMA.md §2.6 promised `org_members` from day one and the model
comment promised a `subscription_plans` FK; neither table existed. Both are
created here, plus the org status constraint the schema doc already listed
(`active`/`trial`/`suspended`).

Plan catalogue is seeded with two honest rows at zero price — no payment
provider is integrated, so nothing pretends to bill (D-068 §4).
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0010"
down_revision: Union[str, None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PLANS = {
    # key: (name, price_cents, seats, features)
    "free": ("Free", 0, 30, {"custom_content": False, "analytics": "basic"}),
    "school": ("School", 0, 300, {"custom_content": True, "analytics": "full"}),
}


def upgrade() -> None:
    op.create_table(
        "subscription_plans",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("price_cents", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("currency", sa.Text(), nullable=False, server_default="INR"),
        sa.Column("seats", sa.Integer(), nullable=True),
        sa.Column(
            "features",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("key", name="subscription_plans_key_key"),
    )

    # The FK the Organization model has claimed since Phase 2.
    op.create_foreign_key(
        "fk_organizations_plan_id",
        "organizations",
        "subscription_plans",
        ["plan_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_table(
        "org_members",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id", postgresql.UUID(as_uuid=True), nullable=False
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role_key", sa.Text(), nullable=False, server_default="student"),
        sa.Column("status", sa.Text(), nullable=False, server_default="active"),
        sa.Column("invited_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("joined_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_org_members_organization",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_org_members_user", ondelete="CASCADE"
        ),
        sa.CheckConstraint(
            "status IN ('invited','active','suspended','removed')",
            name="ck_org_members_status",
        ),
        sa.CheckConstraint(
            "status <> 'active' OR joined_at IS NOT NULL",
            name="ck_org_members_joined",
        ),
    )
    op.create_index(
        "uq_org_members_org_user",
        "org_members",
        ["organization_id", "user_id"],
        unique=True,
    )
    op.create_index("ix_org_members_user_id", "org_members", ["user_id"])
    op.create_index(
        "ix_org_members_org_status", "org_members", ["organization_id", "status"]
    )

    # organizations.status was free text; the schema doc always said three values.
    op.create_check_constraint(
        "ck_organizations_status",
        "organizations",
        "status IN ('active','trial','suspended')",
    )

    # --- idempotent plan seed ---
    import json

    for key, (name, price, seats, features) in PLANS.items():
        # The JSON literal is inlined (not bound) so psycopg never has to
        # adapt a dict; `gen_random_uuid()` is core since PG 13.
        payload = json.dumps(features).replace("'", "''")
        op.execute(
            sa.text(
                "INSERT INTO subscription_plans "
                "(id, key, name, price_cents, seats, features) "
                "VALUES (gen_random_uuid(), :key, :name, :price, :seats, "
                f"'{payload}'::jsonb) "
                "ON CONFLICT (key) DO NOTHING"
            ).bindparams(key=key, name=name, price=price, seats=seats)
        )


def downgrade() -> None:
    op.drop_constraint("ck_organizations_status", "organizations", type_="check")
    op.drop_index("ix_org_members_org_status", table_name="org_members")
    op.drop_index("ix_org_members_user_id", table_name="org_members")
    op.drop_index("uq_org_members_org_user", table_name="org_members")
    op.drop_table("org_members")
    op.drop_constraint(
        "fk_organizations_plan_id", "organizations", type_="foreignkey"
    )
    op.drop_table("subscription_plans")
