"""gamification core rewards: ledgers, badges, achievements, streaks
(Phase 8)

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-08

Implements DATABASE_SCHEMA §5.1–5.4 (D-032 core-rewards scope).
Missions / challenges / leaderboards (§5.5–5.7) are a later phase.
Notes:
- Partial UNIQUE(event_id) WHERE NOT NULL on ledgers and grant tables =
  the no-double-rewards guarantee (duplicate-reward phase gate).
- xp_ledger CHECK delta > 0 (earn-only); coins allow negative only for
  spend/correction reasons per schema.
- `badges`/`achievements` get created_at/updated_at timestamps —
  additive implementation detail consistent with all definition tables.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

REWARD_REASONS = (
    "level_complete,practice,streak,mission,ad_reward,purchase,correction"
)
SOURCE_TYPES = "attempt,session,achievement,admin,system"


def upgrade() -> None:
    # --- ledgers (identical shape, different money rules) ---
    op.create_table(
        "xp_ledger",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", name="fk_xp_ledger_user",
                          ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("delta", sa.BigInteger(), nullable=False),
        sa.Column("balance_after", sa.BigInteger(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("source_type", sa.Text(), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id",
                          name="fk_xp_ledger_organization",
                          ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at", sa.TIMESTAMP(timezone=True), nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "reason IN ('level_complete','practice','streak','mission',"
            "'ad_reward','purchase','correction')",
            name="ck_xp_ledger_reason",
        ),
        sa.CheckConstraint(
            "source_type IN ('attempt','session','achievement','admin',"
            "'system')",
            name="ck_xp_ledger_source_type",
        ),
        sa.CheckConstraint("delta > 0", name="ck_xp_ledger_positive"),
    )
    op.create_index(
        "uq_xp_ledger_event", "xp_ledger", ["event_id"],
        unique=True,
        postgresql_where=sa.text("event_id IS NOT NULL"),
    )
    op.create_index(
        "ix_xp_ledger_user_created", "xp_ledger",
        ["user_id", sa.text("created_at DESC")],
    )

    op.create_table(
        "coin_ledger",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", name="fk_coin_ledger_user",
                          ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("delta", sa.BigInteger(), nullable=False),
        sa.Column("balance_after", sa.BigInteger(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("source_type", sa.Text(), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id",
                          name="fk_coin_ledger_organization",
                          ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at", sa.TIMESTAMP(timezone=True), nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "reason IN ('level_complete','practice','streak','mission',"
            "'ad_reward','purchase','correction')",
            name="ck_coin_ledger_reason",
        ),
        sa.CheckConstraint(
            "source_type IN ('attempt','session','achievement','admin',"
            "'system')",
            name="ck_coin_ledger_source_type",
        ),
        # negative coins only for spend/correction reasons (schema §5.1)
        sa.CheckConstraint(
            "delta > 0 OR reason IN ('purchase','correction')",
            name="ck_coin_ledger_spend",
        ),
    )
    op.create_index(
        "uq_coin_ledger_event", "coin_ledger", ["event_id"],
        unique=True,
        postgresql_where=sa.text("event_id IS NOT NULL"),
    )
    op.create_index(
        "ix_coin_ledger_user_created", "coin_ledger",
        ["user_id", sa.text("created_at DESC")],
    )

    # --- badges ---
    op.create_table(
        "badges",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("key", sa.Text(), nullable=False, unique=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("icon_url", sa.Text(), nullable=True),
        sa.Column(
            "tier", sa.Integer(), nullable=False, server_default=sa.text("1"),
        ),
        sa.Column(
            "condition",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "status", sa.Text(), nullable=False, server_default="draft",
        ),
        sa.Column(
            "display_order", sa.Integer(), nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id", name="fk_badges_organization",
                          ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at", sa.TIMESTAMP(timezone=True), nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at", sa.TIMESTAMP(timezone=True), nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "status IN ('draft','published')", name="ck_badges_status",
        ),
    )

    op.create_table(
        "user_badges",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", name="fk_user_badges_user",
                          ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column(
            "badge_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("badges.id", name="fk_user_badges_badge",
                          ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "awarded_at", sa.TIMESTAMP(timezone=True), nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_index(
        "uq_user_badges_event", "user_badges", ["event_id"],
        unique=True,
        postgresql_where=sa.text("event_id IS NOT NULL"),
    )

    # --- achievements (same pattern as badges) ---
    op.create_table(
        "achievements",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("key", sa.Text(), nullable=False, unique=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("icon_url", sa.Text(), nullable=True),
        sa.Column(
            "tier", sa.Integer(), nullable=False, server_default=sa.text("1"),
        ),
        sa.Column(
            "condition",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "status", sa.Text(), nullable=False, server_default="draft",
        ),
        sa.Column(
            "display_order", sa.Integer(), nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id",
                          name="fk_achievements_organization",
                          ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at", sa.TIMESTAMP(timezone=True), nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at", sa.TIMESTAMP(timezone=True), nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "status IN ('draft','published')",
            name="ck_achievements_status",
        ),
    )

    op.create_table(
        "user_achievements",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", name="fk_user_achievements_user",
                          ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column(
            "achievement_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("achievements.id",
                          name="fk_user_achievements_achievement",
                          ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "awarded_at", sa.TIMESTAMP(timezone=True), nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_index(
        "uq_user_achievements_event", "user_achievements", ["event_id"],
        unique=True,
        postgresql_where=sa.text("event_id IS NOT NULL"),
    )

    # --- streaks ---
    op.create_table(
        "user_streaks",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", name="fk_user_streaks_user",
                          ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column(
            "current_daily", sa.Integer(), nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "longest_daily", sa.Integer(), nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "current_weekly", sa.Integer(), nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("last_activity_date", sa.Date(), nullable=True),
        sa.Column(
            "updated_at", sa.TIMESTAMP(timezone=True), nullable=False,
            server_default=sa.func.now(),
        ),
    )


def downgrade() -> None:
    op.drop_table("user_streaks")
    op.drop_table("user_achievements")
    op.drop_table("achievements")
    op.drop_table("user_badges")
    op.drop_table("badges")
    op.drop_table("coin_ledger")
    op.drop_table("xp_ledger")
