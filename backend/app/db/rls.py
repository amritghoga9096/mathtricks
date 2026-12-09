"""Row-Level Security context (Phase 18, D-079).

DATABASE_SCHEMA.md §12 calls RLS the *safety net* under repository scoping:
if a query ever forgets `organization_id`, Postgres refuses the rows instead
of returning another tenant's data. Two things follow from "safety net":

1. **RLS never makes a decision the app could not.** It only narrows. A
   request that resolves no tenant sees platform rows (`organization_id IS
   NULL`), which is exactly what the repositories already do.
2. **It must not silently break background work.** The email outbox drain,
   migrations, audits and the admin login run with no tenant and legitimately
   touch rows across organizations. Those run under a role that *bypasses*
   RLS, instead of us sprinkling `SET` calls through Celery tasks.

Mechanism: a per-request session GUC, `app.organization_id`, set with
`set_config(..., is_local => true)` so it dies with the transaction and can
never leak into the next request that borrows the pooled connection.
"""

import uuid
from contextlib import contextmanager

from sqlalchemy import text
from sqlalchemy.orm import Session

GUC = "app.organization_id"

#: Tables with an `organization_id` column, in dependency-free order.
#: Kept here rather than in the migration so the policy list has one home and
#: a test can assert it matches the models.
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


def set_tenant(db: Session, organization_id: uuid.UUID | None) -> None:
    """Bind the current transaction to a tenant (`None` ⇒ platform rows).

    `is_local=true` scopes the setting to the transaction: pooled connections
    hand the next request a clean slate, which is the whole reason not to use
    a plain `SET`.
    """
    value = "" if organization_id is None else str(organization_id)
    db.execute(
        text("SELECT set_config(:name, :value, true)"),
        {"name": GUC, "value": value},
    )


def current_tenant(db: Session) -> uuid.UUID | None:
    raw = db.execute(text("SELECT current_setting(:name, true)"), {"name": GUC}).scalar()
    if not raw:
        return None
    try:
        return uuid.UUID(str(raw))
    except ValueError:
        return None


@contextmanager
def tenant_scope(db: Session, organization_id: uuid.UUID | None):
    """Set the tenant for the block, restoring the previous value after.

    Nested use is fine: the previous value is re-applied on exit rather than
    assumed to be empty, so a service that scopes tighter than its caller does
    not widen the caller's view on the way out.
    """
    previous = current_tenant(db)
    set_tenant(db, organization_id)
    try:
        yield
    finally:
        set_tenant(db, previous)


def assert_rls_is_effective(connection) -> None:
    """Fail fast if RLS is structurally absent (Phase 18, D-087).

    The trap this exists for: the test database connects as `postgres`, which
    is superuser + BYPASSRLS, so migration 0011 lands and *every test still
    passes* whether or not the policies do anything. A green suite is not
    evidence that the safety net is deployed.

    Rather than fail on `rolbypassrls` alone (a staging box may legitimately
    run as owner), this checks the two things that make the net real:
    policies exist, and the connected role is not exempt from them.

    Called at startup in production only. Returns normally in every other
    environment so local/test work is unaffected.
    """
    from sqlalchemy import text

    row = connection.execute(
        text(
            """
            select
              (select count(*) from pg_policies
                where policyname = 'tenant_isolation') as policies,
              (select rolbypassrls from pg_roles
                where rolname = current_user) as bypassrls,
              (select rolsuper from pg_roles
                where rolname = current_user) as is_super
            """
        )
    ).mappings().one()

    policies = row["policies"]
    if policies == 0:
        raise RuntimeError(
            "RLS is not deployed: no 'tenant_isolation' policies found. "
            "Run `alembic upgrade head` (migration 0011) before starting."
        )
    if row["bypassrls"] or row["is_super"]:
        raise RuntimeError(
            f"The application role ({row!r}) is superuser or BYPASSRLS, so "
            "row-level security is silently bypassed and the tenant safety net "
            "is absent. Connect as a dedicated NOBYPASSRLS role; see "
            "SECURITY_REVIEW.md §5 item 1."
        )
