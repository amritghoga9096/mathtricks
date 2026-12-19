"""Learner entitlements — D-171 (Razorpay Plus purchases)

Revision ID: 0019
Revises: 0018
Create Date: 2026-12-18

One row per purchase attempt. `status` walks created -> paid (or failed);
`expires_at` on a paid row is the premium window the app and the ad gate
read. The order id is unique because verify and webhook both resolve by it,
and both must be idempotent against Razorpay's retries.
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "user_entitlements",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", name="fk_entitlements_user", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("plan_key", sa.Text(), nullable=False),
        sa.Column(
            "status",
            sa.Text(),
            server_default="created",
            nullable=False,
        ),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("currency", sa.Text(), nullable=False, server_default="INR"),
        sa.Column("razorpay_order_id", sa.Text(), nullable=True),
        sa.Column("razorpay_payment_id", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "meta",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "status IN ('created','paid','failed','refunded')",
            name="ck_entitlements_status",
        ),
        sa.CheckConstraint("amount > 0", name="ck_entitlements_amount_positive"),
    )
    op.create_index(
        "uq_entitlements_order",
        "user_entitlements",
        ["razorpay_order_id"],
        unique=True,
        postgresql_where=sa.text("razorpay_order_id IS NOT NULL"),
    )
    op.create_index(
        "ix_entitlements_user_status",
        "user_entitlements",
        ["user_id", "status"],
    )


def downgrade() -> None:
    op.drop_index("ix_entitlements_user_status", table_name="user_entitlements")
    op.drop_index("uq_entitlements_order", table_name="user_entitlements")
    op.drop_table("user_entitlements")
