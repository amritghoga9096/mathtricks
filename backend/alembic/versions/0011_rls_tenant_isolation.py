"""row-level security on tenant-owned tables (Phase 18, D-079)

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-08

DATABASE_SCHEMA.md §12: application scoping stays the primary mechanism; RLS
is the safety net that makes a forgotten `organization_id` filter return
nothing instead of another tenant's rows.

Policy shape, identical on every tenant table:

    USING (
        organization_id IS NULL                                  -- platform rows
        OR organization_id = NULLIF(current_setting('app.organization_id', true), '')::uuid
    )

`current_setting(..., true)` returns NULL when unset, so an unscoped session
sees platform rows only — never everything. That is the deliberate direction:
a missing context is a *narrower* view, not an open door.

FORCE ROW LEVEL SECURITY is on as well, so the table owner is not silently
exempt in tests and CI; the bypass path is the `BYPASSRLS` role attribute,
which background workers and migrations use explicitly (see app/db/rls.py).
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0011"
down_revision: Union[str, None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Kept in sync with app/db/rls.py TENANT_TABLES (a test asserts it).
TENANT_TABLES = (
    "user_roles",
    "org_members",
    "content_nodes",
    "questions",
    "levels",
    "practice_sessions",
    "attempts",
    "xp_ledger",
    "coin_ledger",
    "badges",
    "achievements",
    "users",
)

POLICY = (
    "organization_id IS NULL OR organization_id = "
    "NULLIF(current_setting('app.organization_id', true), '')::uuid"
)


def upgrade() -> None:
    for table in TENANT_TABLES:
        op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')
        # Table owners bypass RLS by default; FORCE closes that in tests.
        op.execute(f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY')
        op.execute(
            f'CREATE POLICY tenant_isolation ON "{table}" '
            f"FOR ALL USING ({POLICY}) WITH CHECK ({POLICY})"
        )


def downgrade() -> None:
    for table in reversed(TENANT_TABLES):
        op.execute(f'DROP POLICY IF EXISTS tenant_isolation ON "{table}"')
        op.execute(f'ALTER TABLE "{table}" NO FORCE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY')
