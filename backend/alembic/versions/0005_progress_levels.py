"""progress & level unlock engine: levels, sessions, attempts (Phase 7)

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-08

Implements DATABASE_SCHEMA §4. Notes:
- `levels.badge_id` is intentionally deferred — the `badges` table is
  Phase 8 (gamification); the column is added with that migration.
- `attempts` has no answered_at/processed_at CHECK: offline ingests
  (Phase 9) legitimately carry older answered_at; clock-skew and
  conflict rules are handled per OFFLINE_SYNC_DESIGN.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "levels",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "node_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("content_nodes.id", name="fk_levels_node",
                          ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "display_order", sa.Integer(), nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "question_count", sa.Integer(), nullable=False,
            server_default=sa.text("10"),
        ),
        sa.Column("time_limit_seconds", sa.Integer(), nullable=True),
        sa.Column(
            "min_accuracy_pct", sa.Integer(), nullable=False,
            server_default=sa.text("70"),
        ),
        sa.Column(
            "min_passing_score", sa.Integer(), nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column(
            "required_attempts", sa.Integer(), nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column("max_retries", sa.Integer(), nullable=True),
        sa.Column(
            "xp_reward", sa.BigInteger(), nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "coin_reward", sa.BigInteger(), nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "unlock_rule",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "availability", sa.Text(), nullable=False,
            server_default="always",
        ),
        sa.Column(
            "status", sa.Text(), nullable=False, server_default="draft",
        ),
        sa.Column(
            "content_version", sa.Integer(), nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id", name="fk_levels_organization",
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
            "min_accuracy_pct >= 0 AND min_accuracy_pct <= 100",
            name="ck_levels_min_accuracy",
        ),
        sa.CheckConstraint(
            "min_passing_score >= 0", name="ck_levels_min_passing",
        ),
        sa.CheckConstraint(
            "question_count >= 1", name="ck_levels_question_count",
        ),
        sa.CheckConstraint(
            "availability IN ('always','scheduled')",
            name="ck_levels_availability",
        ),
        sa.CheckConstraint(
            "status IN ('draft','published')", name="ck_levels_status",
        ),
    )
    op.create_index(
        "ix_levels_node_order", "levels", ["node_id", "display_order"]
    )
    op.create_index(
        "ix_levels_org_status", "levels", ["organization_id", "status"]
    )

    op.create_table(
        "level_prerequisites",
        sa.Column(
            "level_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("levels.id", name="fk_level_prereq_level",
                          ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "prereq_level_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("levels.id", name="fk_level_prereq_prereq",
                          ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.CheckConstraint(
            "level_id <> prereq_level_id", name="ck_level_prereq_self",
        ),
    )

    op.create_table(
        "practice_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", name="fk_sessions_user",
                          ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("mode", sa.Text(), nullable=False),
        sa.Column(
            "level_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("levels.id", name="fk_sessions_level",
                          ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "node_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("content_nodes.id", name="fk_sessions_node",
                          ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "started_at", sa.TIMESTAMP(timezone=True), nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("ended_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column(
            "status", sa.Text(), nullable=False,
            server_default="in_progress",
        ),
        sa.Column(
            "total_questions", sa.Integer(), nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "answered", sa.Integer(), nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "correct_count", sa.Integer(), nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "score", sa.Integer(), nullable=False, server_default=sa.text("0"),
        ),
        sa.Column("duration_ms", sa.BigInteger(), nullable=True),
        sa.Column(
            "source", sa.Text(), nullable=False, server_default="online",
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id",
                          name="fk_sessions_organization",
                          ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at", sa.TIMESTAMP(timezone=True), nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "mode IN ('level','free','sprint','daily_challenge')",
            name="ck_sessions_mode",
        ),
        sa.CheckConstraint(
            "status IN ('in_progress','completed','abandoned')",
            name="ck_sessions_status",
        ),
        sa.CheckConstraint(
            "source IN ('online','offline')", name="ck_sessions_source",
        ),
    )
    op.create_index(
        "ix_sessions_user_started", "practice_sessions",
        ["user_id", sa.text("started_at DESC")],
    )
    op.create_index(
        "ix_sessions_mode_started", "practice_sessions",
        ["mode", sa.text("started_at DESC")],
    )
    op.create_index(
        "ix_sessions_org_started", "practice_sessions",
        ["organization_id", sa.text("started_at DESC")],
    )

    op.create_table(
        "attempts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", name="fk_attempts_user",
                          ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "session_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("practice_sessions.id", name="fk_attempts_session",
                          ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "question_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("questions.id", name="fk_attempts_question",
                          ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "answer_given", postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("is_correct", sa.Boolean(), nullable=True),
        sa.Column(
            "time_spent_ms", sa.BigInteger(), nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("answered_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column(
            "client_timestamp", sa.TIMESTAMP(timezone=True), nullable=True,
        ),
        sa.Column(
            "processed_at", sa.TIMESTAMP(timezone=True), nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "source", sa.Text(), nullable=False, server_default="online",
        ),
        sa.Column(
            "content_version", sa.Integer(), nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column(
            "validation_status", sa.Text(), nullable=False,
            server_default="accepted",
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id",
                          name="fk_attempts_organization",
                          ondelete="SET NULL"),
            nullable=True,
        ),
        # duplicate-sync guard (OFFLINE_SYNC_DESIGN §5)
        sa.UniqueConstraint(
            "user_id", "event_id", name="uq_attempts_user_event",
        ),
        sa.CheckConstraint(
            "source IN ('online','offline')", name="ck_attempts_source",
        ),
        sa.CheckConstraint(
            "validation_status IN ('accepted','rejected','quarantined')",
            name="ck_attempts_validation_status",
        ),
    )
    op.create_index(
        "ix_attempts_user_answered", "attempts",
        ["user_id", sa.text("answered_at DESC")],
    )
    op.create_index("ix_attempts_question", "attempts", ["question_id"])
    op.create_index("ix_attempts_session", "attempts", ["session_id"])

    op.create_table(
        "user_level_progress",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", name="fk_progress_user",
                          ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column(
            "level_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("levels.id", name="fk_progress_level",
                          ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "status", sa.Text(), nullable=False,
            server_default="in_progress",
        ),
        sa.Column(
            "attempts_count", sa.Integer(), nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "best_score", sa.Integer(), nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "best_accuracy_pct", sa.Integer(), nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "completed_at", sa.TIMESTAMP(timezone=True), nullable=True,
        ),
        sa.Column(
            "confirmed", sa.Boolean(), nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "updated_at", sa.TIMESTAMP(timezone=True), nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "status IN ('in_progress','completed')",
            name="ck_progress_status",
        ),
    )
    op.create_index(
        "ix_progress_user_status", "user_level_progress",
        ["user_id", "status"],
    )


def downgrade() -> None:
    op.drop_table("user_level_progress")
    op.drop_table("attempts")
    op.drop_table("practice_sessions")
    op.drop_table("level_prerequisites")
    op.drop_table("levels")
