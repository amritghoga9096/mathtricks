"""a named pre-authentication read window on the login tables (Phase 35, D-140)

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-13

The `tenant_isolation` policy on every table is:

    organization_id IS NULL
    OR organization_id = NULLIF(current_setting('app.organization_id', true), '')::uuid

Before authentication no tenant is known, so the second branch is false and only
platform rows are visible. Every real account has an organization, so
`get_user_by_email` -- the first query a login flow makes -- returned nothing and
answered `401` to a correct password. On the NOBYPASSRLS role that D-087
requires, that is every login in production.

Fixing the lookup alone is not enough. A login then has to answer two more
questions before it can issue a token, and both read a tenant table:

    is this account allowed here?     user_roles  (get_admin_role_keys,
                                                   _load_role_keys)
    which tenants may it open?        org_members (get_user_organizations,
                                                   add_member lookup)

Without those, an org admin's own grants are invisible to the login that is
supposed to honour them.

The fix is not "let the app bypass RLS". It is to name the reads that
legitimately have to cross tenants before a tenant exists, and confine them:

    organization_id IS NULL
    OR organization_id = <GUC>
    OR current_setting('app.identity_unbound', true) = 'on'

`app.identity_unbound` is set with `set_config(..., is_local => true)` inside
`app.db.rls.identity_scope`, which wraps exactly the pre-authentication call
sites and dies with the transaction (and is re-armed on each new one).

Scope of the change: **three tables a login must read before a tenant exists**
(`users`, `user_roles`, `org_members`). Every other tenant table keeps the
original policy unchanged, and even these three are unchanged for any query that
opens outside `identity_scope`.
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0016"
down_revision: Union[str, None] = "0015"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# The minimum a login must read before it can know which tenant it is acting in.
PREAUTH_TABLES = ("users", "user_roles", "org_members")

ORIGINAL = (
    "organization_id IS NULL OR organization_id = "
    "NULLIF(current_setting('app.organization_id', true), '')::uuid"
)

WITH_PREAUTH = (
    ORIGINAL + " OR current_setting('app.identity_unbound', true) = 'on'"
)


def _repolicy(using: str) -> None:
    for table in PREAUTH_TABLES:
        op.execute(f'DROP POLICY IF EXISTS tenant_isolation ON "{table}"')
        op.execute(
            f'CREATE POLICY tenant_isolation ON "{table}" '
            f"FOR ALL USING ({using}) WITH CHECK ({using})"
        )


def upgrade() -> None:
    _repolicy(WITH_PREAUTH)


def downgrade() -> None:
    _repolicy(ORIGINAL)
