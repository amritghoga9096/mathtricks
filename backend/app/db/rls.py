"""Row-Level Security context (Phase 18, D-079).

DATABASE_SCHEMA.md §12 calls RLS the *safety net* under repository scoping:
if a query ever forgets `organization_id`, Postgres refuses the rows instead
of returning another tenant's data. Two things follow from "safety net":

1. **RLS never makes a decision the app could not.** It only narrows. A
   request that resolves no tenant sees platform rows (`organization_id IS
   NULL`), which is exactly what the repositories already do.
2. **It must not silently break background work.** The email outbox drain,
   migrations and audits run with no tenant and legitimately touch rows across
   organizations. Those *should* run under a role that bypasses RLS instead of
   us sprinkling `SET` calls through Celery tasks -- **but no such role exists**
   (one role, one `DATABASE_URL`, no second engine): see D-140, which is what
   that gap cost. The one gap that is closed is identity resolution, via
   `identity_scope` below, because it cannot wait for that role.

Mechanism: a per-request session GUC, `app.organization_id`, set with
`set_config(..., is_local => true)` so it dies with the transaction and can
never leak into the next request that borrows the pooled connection.
"""

import uuid
from contextlib import contextmanager

from sqlalchemy import event, text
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


# ---------------------------------------------------------------------------
# The pre-authentication window (D-140)
# ---------------------------------------------------------------------------
#
# The RLS policy is `organization_id IS NULL OR organization_id = <GUC>`. Before
# a request is authenticated there is no GUC, so the policy reduces to *platform
# rows only* -- and every real account has an organization. Both login flows
# begin with `get_user_by_email`, which therefore returned `None` for everyone,
# answering `401` to a correct password on any deployment that uses the
# NOBYPASSRLS role D-087 requires.
#
# The net was right and the application was genuinely unscoped. What was missing
# was an *explicit* statement of the one thing that legitimately has to read
# across tenants before a tenant is known: "which account is this?". So it is
# named here, it expires with the transaction, and it is limited to a SELECT on
# the identity table.
#
# `app.is_preauth` is checked by a small addition to the `users` policy (see
# migration 0016). Nothing else changes: every other table, and every query that
# has already resolved a tenant, still sees exactly what it did before.

IDENTITY_GUC = "app.identity_unbound"


@contextmanager
def identity_scope(db: Session):
    """Widen the identity reads to all tenants while the caller is unnamed.

    `users`, `user_roles` and `org_members` are tenant-scoped, but *resolving
    who is calling* happens strictly before a tenant can be bound: the row that
    says which tenant to bind is one of the rows the policy hides. Login is the
    obvious case; restoring a session is the same case, and the one that made
    this a two-part bug (D-140). So the window is defined by what it is for --
    identity resolution -- not by when it runs.

    Use it for nothing else: never around a tenant's own data, never around a
    write that is not itself the point of the credential, and never after
    `resolve_organization` has bound a tenant. The call sites are pinned by a
    static test.

    `is_local => true` means the setting dies with the transaction, so a pooled
    connection cannot carry it into the next request. It is re-armed on
    `after_begin` because a flow can commit half-way through (`login` issues the
    refresh token and commits, then serialises the user); a transaction-scoped
    setting that is not reinstalled leaves the next read -- the one that
    re-validates the loaded `User` -- under the narrowed policy, which answers
    `ObjectDeletedError` instead of a login.
    """
    statement = text("SELECT set_config(:name, 'on', true)")

    def _rearm(_session, _transaction, connection) -> None:
        connection.execute(statement, {"name": IDENTITY_GUC})

    db.execute(statement, {"name": IDENTITY_GUC})
    event.listen(db, "after_begin", _rearm)
    try:
        yield
    finally:
        event.remove(db, "after_begin", _rearm)
        # Not optional: the scope closes while the *same* transaction keeps
        # serving the request, so leaving the widen on would exempt everything
        # the handler does next. Guarded by `in_transaction` so the reset never
        # opens a transaction of its own.
        if db.in_transaction():
            db.execute(
                text("SELECT set_config(:name, 'off', true)"), {"name": IDENTITY_GUC}
            )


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
