"""transactional email outbox (Phase 16, D-063)

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-08

Request handlers enqueue mail inside their own transaction and a drain
worker delivers it, so SMTP slowness can never turn a password reset into
a 500, and a failed send is retried with backoff instead of vanishing.

- status: queued | sending | sent | failed
- attempts + next_attempt_at drive exponential backoff
- last_error is the human-readable reason shown in /admin/outbox
- (status, next_attempt_at) index supports the due-row claim query
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_STATUS_SQL = "('queued','sending','sent','failed')"


def upgrade() -> None:
    op.create_table(
        "email_outbox",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("to_email", sa.Text(), nullable=False),
        sa.Column("subject", sa.Text(), nullable=False),
        sa.Column("body_text", sa.Text(), nullable=False),
        sa.Column(
            "template_key",
            sa.Text(),
            nullable=False,
            server_default="generic",
        ),
        sa.Column(
            "status", sa.Text(), nullable=False, server_default="queued"
        ),
        sa.Column(
            "attempts", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column(
            "next_attempt_at", sa.TIMESTAMP(timezone=True), nullable=True
        ),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("sent_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            f"status IN {_STATUS_SQL}", name="ck_email_outbox_status"
        ),
    )
    op.create_index(
        "ix_email_outbox_status_due",
        "email_outbox",
        ["status", "next_attempt_at"],
    )
    op.create_index("ix_email_outbox_created", "email_outbox", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_email_outbox_created", table_name="email_outbox")
    op.drop_index("ix_email_outbox_status_due", table_name="email_outbox")
    op.drop_table("email_outbox")
