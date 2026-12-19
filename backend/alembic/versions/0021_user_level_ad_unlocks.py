"""Rewarded-ad level unlocks — D-169.

Revision ID: 0021
Revises: 0020
Create Date: 2026-12-08
"""
from sqlalchemy import text

from alembic import op

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Unlock state is otherwise *derived* from rules + progress; an ad
    # unlock is an exception the learner earns by watching a rewarded
    # ad, so it needs its own durable row (unique per user+level).
    op.execute(
        text("""
        CREATE TABLE IF NOT EXISTS user_level_ad_unlocks (
            id uuid PRIMARY KEY,
            user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            level_id uuid NOT NULL REFERENCES levels(id) ON DELETE CASCADE,
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (user_id, level_id)
        )
        """)
    )


def downgrade() -> None:
    op.execute(text("DROP TABLE IF EXISTS user_level_ad_unlocks"))
