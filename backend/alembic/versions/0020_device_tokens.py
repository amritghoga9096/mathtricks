"""Device push tokens (FCM) — D-172.

Revision ID: 31a2c909
Revises: 019
Create Date: 2026-12-08
"""
from sqlalchemy import text

from alembic import op

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # id has no DB-side default: the ORM assigns uuid4 (same pattern as
    # users.id) — no pgcrypto extension needed, which the app role
    # cannot create anyway (D-155 split privileges).
    op.execute(
        text("""
        CREATE TABLE IF NOT EXISTS device_tokens (
            id uuid PRIMARY KEY,
            user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            token text NOT NULL UNIQUE,
            platform text NOT NULL DEFAULT 'android',
            created_at timestamptz NOT NULL DEFAULT now(),
            last_seen_at timestamptz NOT NULL DEFAULT now()
        )
        """)
    )
    op.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_device_tokens_user_id "
            "ON device_tokens (user_id)"
        )
    )


def downgrade() -> None:
    op.execute(text("DROP TABLE IF EXISTS device_tokens"))
