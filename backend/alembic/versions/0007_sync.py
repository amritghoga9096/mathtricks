"""offline sync: sync_events ingest log + sync_state watermark
(Phase 9)

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-08

Implements DATABASE_SCHEMA §9.1/§9.2 exactly (offline sync design):
- sync_events: idempotency on UNIQUE(user_id, event_id) — a duplicate
  submission returns the existing result (never reprocessed).
  status ∈ received | processed | rejected | quarantined; rejected/
  quarantined rows are the client-facing quarantine record (never
  blindly retried).
- sync_state: per (user, device) watermark — last_seq monotonic,
  server_watermark for GET /sync/changes clients.

Notes:
- seq ordering is enforced by client batching in the MVP (D-037);
  server stores seq + device_id for audit and future enforcement.
- payload/result are JSONB: type-specific per-event response detail.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0007"
down_revision: Union[str, None] = "0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

EVENT_TYPES = "ATTEMPT,PROGRESS,ANALYTIC,PREFERENCE"
EVENT_STATUSES = "received,processed,rejected,quarantined"
_TYPES_SQL = "('" + EVENT_TYPES.replace(",", "','") + "')"
_STATUSES_SQL = "('" + EVENT_STATUSES.replace(",", "','") + "')"


def upgrade() -> None:
    # --- §9.1 sync_events ---
    op.create_table(
        "sync_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "event_id", postgresql.UUID(as_uuid=True), nullable=False
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("seq", sa.BigInteger(), nullable=False),
        sa.Column("device_id", sa.Text(), nullable=True),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "client_timestamp", sa.TIMESTAMP(timezone=True), nullable=True
        ),
        sa.Column(
            "status", sa.Text(), nullable=False, server_default="received"
        ),
        sa.Column(
            "result",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "received_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "processed_at", sa.TIMESTAMP(timezone=True), nullable=True
        ),
        sa.UniqueConstraint(
            "user_id", "event_id", name="uq_sync_events_user_event"
        ),
        sa.CheckConstraint(
            f"type IN {_TYPES_SQL}", name="ck_sync_events_type"
        ),
        sa.CheckConstraint(
            f"status IN {_STATUSES_SQL}", name="ck_sync_events_status"
        ),
    )
    op.create_index(
        "ix_sync_events_user_status_received",
        "sync_events",
        ["user_id", "status", "received_at"],
    )
    op.create_index(
        "ix_sync_events_user_seq", "sync_events", ["user_id", "seq"]
    )

    # --- §9.2 sync_state (per device watermark) ---
    op.create_table(
        "sync_state",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("device_id", sa.Text(), nullable=False),
        sa.Column(
            "last_seq",
            sa.BigInteger(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "last_sync_at", sa.TIMESTAMP(timezone=True), nullable=True
        ),
        sa.Column(
            "server_watermark", sa.TIMESTAMP(timezone=True), nullable=True
        ),
        sa.Column(
            "client_state",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.PrimaryKeyConstraint("user_id", "device_id"),
    )


def downgrade() -> None:
    op.drop_table("sync_state")
    op.drop_index("ix_sync_events_user_seq", table_name="sync_events")
    op.drop_index(
        "ix_sync_events_user_status_received", table_name="sync_events"
    )
    op.drop_table("sync_events")
