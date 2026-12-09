"""partial indexes for active rows (Phase 18, D-084)

The roadmap asks for partial indexes on the *active* slice of tables whose hot
queries only ever look at that slice (`DATABASE_SCHEMA.md` §11). Measured three
cases:

* `sync_events` had indexes on `(user_id, status, received_at)` and
  `(user_id, seq)` but nothing for the worker's *global* "give me the next
  batch of pending events" query — a leading `user_id` cannot serve a scan
  across all users, so every drain was a sequential scan over a table that
  only ever grows.
* `practice_sessions` active-session lookup filtered `user_id` + status
  `in_progress` + ordered by `started_at`; the existing index covers all
  statuses including the millions of finished ones.
* `content_nodes` published-only listing.

Refresh tokens already had a partial active index (D-006), so it is left alone.

Revision ID: 0012
Revises: 0011
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


# (index name, table, columns, predicate, why)
_INDEXES = [
    (
        "ix_sync_events_pending",
        "sync_events",
        ["status", "received_at"],
        "status = 'received'",
        "worker drain: pending events in arrival order; stays small because "
        "processed rows leave the predicate",
    ),
    (
        "ix_sessions_user_active",
        "practice_sessions",
        ["user_id", "started_at"],
        "status = 'in_progress'",
        "one active session per user is the hot path on every session start",
    ),
    (
        "ix_content_nodes_published",
        "content_nodes",
        ["organization_id", "type", "display_order"],
        "status = 'published' AND deleted_at IS NULL",
        "student browsing only ever reads the published slice",
    ),
]


def upgrade() -> None:
    for name, table, columns, predicate, _why in _INDEXES:
        op.create_index(
            name,
            table,
            columns,
            unique=False,
            postgresql_where=sa.text(predicate) if predicate else None,
        )


def downgrade() -> None:
    for name, table, _columns, _predicate, _why in reversed(_INDEXES):
        op.drop_index(name, table_name=table)
