"""practice sessions were never stamped with a tenant (Phase 24, D-116)

**The bug this fixes.** `start_session` built a `PracticeSession` without ever
setting `organization_id`, so every session was born platform-owned regardless
of which school it was started in:

    session = PracticeSession(..., source=source)   # no organization_id

Two consequences, both reachable by any student with two schools:

1. `active_session(db, user.id)` filters on user and status only, so a session
   left open in school A blocked *every* new session in school B with
   `409 session_in_progress`, and the 409 body carried A's session id. The
   student could not practise in B until they went back to A.
2. Because no session had a tenant, no tenant-aware session query could have
   existed — the column was there, the value never was.

`attempts` had the same gap and is now written with the session's tenant.
`user_level_progress` is keyed by `level_id`, which is already tenant-scoped
(D-080), so it needs no tenant column of its own — it borrows one correctly.

**The backfill, and why it is only an approximation.** Sessions started before
this change genuinely do not know their tenant. The only evidence left is the
level they were run against: a level's `organization_id` is its school, and
`level_id` was already tenant-checked at start time (D-080), so attributing a
session to its level's school is sound. Free-practice sessions have no level and
stay `NULL`, which means platform — the narrower view. The cost of that residual
`NULL` is that a free-practice session left open before the upgrade can still
block a new session in a school, once, until it is finished or abandoned.

**Not narrowing `active_session` for `NULL` sessions.** A `NULL` session is
treated as visible from any tenant, so pre-upgrade work stays resumable rather
than becoming unreachable. That is a deliberate widening for legacy rows only;
new rows always carry a tenant.

Revision ID: 0015
Revises: 0014
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Sessions: attribute by the level they were run against.
    op.execute(
        sa.text(
            """
            UPDATE practice_sessions AS ps
               SET organization_id = lv.organization_id
              FROM levels AS lv
             WHERE ps.level_id = lv.id
               AND ps.organization_id IS NULL
            """
        )
    )
    # Attempts: take the session's tenant.
    op.execute(
        sa.text(
            """
            UPDATE attempts AS at
               SET organization_id = ps.organization_id
              FROM practice_sessions AS ps
             WHERE at.session_id = ps.id
               AND at.organization_id IS NULL
            """
        )
    )


def downgrade() -> None:
    # Nothing to undo: the columns existed before and held NULL. Clearing them
    # back to NULL would destroy information the upgrade inferred correctly for
    # every level-based row, so this is intentionally a no-op.
    pass
