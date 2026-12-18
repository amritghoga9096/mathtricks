"""pg_trgm for admin question search — the Phase-3 plan that never shipped (D-154)

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-14

`DATABASE_SCHEMA.md` promised pg_trgm "in Phase 3" for admin full-text search
on questions, and `PHASE_PROGRESS.md` carried it for years as a known issue:
"not yet executable" — the embedded PG bundle the test suite runs against has
no contrib modules, so a migration that unconditionally created the extension
would kill every local run.

Availability decides instead of the calendar:

- extension present (the `postgres:18` image — production and CI): create it
  and the GIN index that turns the admin's ``ILIKE '%…%'`` search from a
  sequential scan into an index probe;
- absent (embedded bundle): the migration is a no-op — search keeps working,
  merely unindexed, and the suite keeps running.

Nothing about correctness changes: the queries are untouched (plain ILIKE is
exactly what a trigram index serves), the index only changes the plan. The
companion test asserts the index exists **iff** the extension is available, so
the create-branch is proven on CI's Docker PG 18 and the skip-branch on every
local run.
"""

import sqlalchemy as sa

from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    available = conn.execute(
        sa.text(
            "SELECT 1 FROM pg_available_extensions WHERE name = 'pg_trgm'"
        )
    ).scalar()
    if not available:
        # Embedded bundle: no contrib. The invariant test records the absence
        # as deliberate; docs say where it will appear.
        return
    # pg_trgm is a *trusted* extension: the database owner that runs alembic
    # may create it without superuser.
    conn.execute(sa.text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
    conn.execute(
        sa.text(
            "CREATE INDEX IF NOT EXISTS ix_questions_statement_trgm "
            "ON questions USING gin (statement gin_trgm_ops)"
        )
    )


def downgrade() -> None:
    conn = op.get_bind()
    # Index goes; the extension stays. Dropping pg_trgm would fail for any
    # other consumer and an extension with no index of ours is inert.
    conn.execute(
        sa.text("DROP INDEX IF EXISTS ix_questions_statement_trgm")
    )
