"""Row-Level Security is a real safety net, tested as one (Phase 18, D-079).

The point of RLS is to catch a bug the application has not made yet, so the
test has to be able to see it fire. That means connecting as a role that
**cannot** bypass RLS: the suite's own superuser bypasses it silently (it did
— the migration landed and every existing test still passed, which is exactly
the false confidence this file exists to remove).

So each test here opens a second engine as `mathtricks_app` (NOSUPERUSER,
NOBYPASSRLS) and asserts on what Postgres itself returns.
"""

import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.db.rls import GUC, TENANT_TABLES, current_tenant, set_tenant, tenant_scope
from app.db.session import SessionLocal, engine
from tests.conftest import requires_db

pytestmark = requires_db

SCOPED_ROLE = "mathtricks_app"


def _quote_literal(value: str) -> str:
    """A Postgres string literal. ALTER ROLE takes a constant, not a parameter."""
    return "'" + value.replace("'", "''") + "'"


def _scoped_password() -> str | None:
    """The password the scoped role needs, or None when the server wants none.

    A test server reached over a unix socket with `trust` accepts this role
    with no password (that is the local pgserver default). CI's `postgres:18`
    service is reached over TCP, where the image's pg_hba.conf demands
    `scram-sha-256` for *every* role (D-119) -- there is no trust rule. So the
    password has to be derived from the environment rather than assumed absent:
    if the superuser URL carries one, this server does password auth, and the
    throwaway role needs the same one.
    """
    return engine.url.password or None


def _ensure_scoped_role() -> None:
    """Create the non-bypass role and grant it DML on the tenant tables."""
    pw = _scoped_password()
    with engine.connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_roles WHERE rolname = :name"), {"name": SCOPED_ROLE}
        ).scalar()
        if not exists:
            # LOGIN, not NOLOGIN: the point is to connect *as* this role so
            # RLS applies. It is a throwaway test-database role with no
            # password; production grants nothing like this to the app user.
            conn.execute(text(f"CREATE ROLE {SCOPED_ROLE} LOGIN NOSUPERUSER NOBYPASSRLS"))
        if pw is not None:
            # Also for a role left over from an earlier run, and for the case
            # where the cluster was recreated with password auth but the role
            # survived a database-level reset. Idempotent on purpose.
            conn.execute(text(f"ALTER ROLE {SCOPED_ROLE} PASSWORD {_quote_literal(pw)}"))
        for table in TENANT_TABLES:
            conn.execute(
                text(f'GRANT SELECT, INSERT, UPDATE, DELETE ON "{table}" TO {SCOPED_ROLE}')
            )
        conn.commit()


def _scoped_engine():
    """Engine connected as the non-superuser role (RLS actually applies).

    Built with `URL.set(username=...)`, not string replacement (D-117b).

    The previous version did `str(engine.url).replace("postgres@", ...)`. That
    only works when the URL has no password:

        socket URL : postgres@/postgres?host=...   -> mathtricks_app@/postgres?...
        CI URL     : postgres:postgres@localhost  -> postgres:mathtricks_app@...

    With a password the substring match lands on the *password*, so the CI test
    connected as `postgres` with the password `mathtricks_app` and got
    "password authentication failed for user postgres" — which the job reported
    as an operational error, not as "this test has never run in CI". The
    fixture's own `assert current_user == SCOPED_ROLE` would have caught it
    immediately; it never got that far.
    """
    # `password=""` not `None` when the server wants none: SQLAlchemy treats
    # None as "leave it alone" and would keep the superuser's password on the
    # scoped role. When the server *does* want one, send the role's own.
    return create_engine(engine.url.set(username=SCOPED_ROLE, password=_scoped_password() or ""))


@pytest.fixture(scope="module")
def scoped():
    # The role is created per test database, not by the migration: production
    # already has a restricted application role, and a migration that creates
    # roles would need CREATEROLE privileges we should not hand it.
    _ensure_scoped_role()
    eng = _scoped_engine()
    maker = sessionmaker(bind=eng, future=True)
    try:
        with eng.connect() as conn:
            assert conn.execute(text("select current_user")).scalar() == SCOPED_ROLE
            assert (
                conn.execute(
                    text("select rolbypassrls from pg_roles where rolname=current_user")
                ).scalar()
                is False
            )
        yield maker
    finally:
        eng.dispose()


def _make_org() -> uuid.UUID:
    from app.db.models.organization import Organization

    db = SessionLocal()
    try:
        slug = f"rls-{uuid.uuid4().hex[:8]}"
        org = Organization(id=uuid.uuid4(), name=slug, slug=slug, status="active")
        db.add(org)
        db.commit()
        return org.id
    finally:
        db.close()


def _make_node(org: uuid.UUID | None, title: str) -> uuid.UUID:
    from app.db.models.content import ContentNode

    db = SessionLocal()
    try:
        node = ContentNode(
            id=uuid.uuid4(),
            parent_id=None,
            type="category",
            slug=f"rls-{uuid.uuid4().hex[:10]}",
            title=title,
            display_order=0,
            status="published",
            organization_id=org,
        )
        db.add(node)
        db.commit()
        return node.id
    finally:
        db.close()


def _titles(db) -> set[str]:
    return {r[0] for r in db.execute(text("SELECT title FROM content_nodes")).all()}


# ---------------------------------------------------------------------------
# The safety net itself
# ---------------------------------------------------------------------------


def test_policy_list_matches_the_models():
    """A new tenant table without a policy is a hole nobody would notice."""
    from app.db.models.base_meta import tenant_tables  # local import, see below

    # A column with an organization_id normally implies a policy; the
    # exemptions carry a written reason (D-096) so a new table cannot hide.
    assert set(tenant_tables()) == set(TENANT_TABLES)
    from app.db.models.base_meta import rls_exempt_tables

    asserted = set(tenant_tables()) | set(rls_exempt_tables())
    from app.db.base import Base

    with_column = {t.name for t in Base.metadata.sorted_tables if "organization_id" in t.columns}
    assert with_column <= asserted, (
        f"tenant tables with no policy or reason: {with_column - asserted}"
    )


def test_without_a_tenant_only_platform_rows_are_visible(scoped):
    org = _make_org()
    _make_node(org, "rls org node")
    _make_node(None, "rls platform node")

    db = scoped()
    try:
        titles = _titles(db)
        # No GUC set: platform content only. Never everything.
        assert "rls platform node" in titles
        assert "rls org node" not in titles
    finally:
        db.close()


def test_setting_the_tenant_reveals_that_tenants_rows(scoped):
    org_a = _make_org()
    org_b = _make_org()
    _make_node(org_a, "rls A node")
    _make_node(org_b, "rls B node")

    db = scoped()
    try:
        set_tenant(db, org_a)
        titles = _titles(db)
        assert "rls A node" in titles
        assert "rls B node" not in titles

        set_tenant(db, org_b)
        titles = _titles(db)
        assert "rls B node" in titles
        assert "rls A node" not in titles
    finally:
        db.rollback()
        db.close()


def test_writes_into_another_tenant_are_refused(scoped):
    """WITH CHECK, not just USING: a scoped session cannot create foreign rows."""
    org_a = _make_org()
    org_b = _make_org()

    db = scoped()
    try:
        set_tenant(db, org_a)
        with pytest.raises(Exception) as excinfo:
            db.execute(
                text(
                    "INSERT INTO content_nodes "
                    "(id, parent_id, type, slug, title, display_order, status, "
                    " organization_id, content_version) "
                    "VALUES (gen_random_uuid(), NULL, 'category', :slug, 'smuggled', "
                    "        0, 'published', :org, 1)"
                ),
                {"slug": f"smuggle-{uuid.uuid4().hex[:8]}", "org": str(org_b)},
            )
        assert "row-level security" in str(excinfo.value).lower()
    finally:
        db.rollback()
        db.close()


def test_a_tenant_cannot_be_widened_by_a_nested_scope(scoped):
    """tenant_scope restores the outer value instead of assuming empty."""
    org_a = _make_org()
    org_b = _make_org()
    _make_node(org_a, "rls outer node")
    _make_node(org_b, "rls inner node")

    db = scoped()
    try:
        set_tenant(db, org_a)
        assert current_tenant(db) == org_a

        with tenant_scope(db, org_b):
            assert current_tenant(db) == org_b
            assert "rls inner node" in _titles(db)

        # Back to A: the outer scope did not leak into the wider one.
        assert current_tenant(db) == org_a
        titles = _titles(db)
        assert "rls outer node" in titles
        assert "rls inner node" not in titles
    finally:
        db.rollback()
        db.close()


def test_tenant_setting_is_transaction_local(scoped):
    """A pooled connection must not carry the tenant into the next request."""
    org = _make_org()
    _make_node(org, "rls leak check node")

    db = scoped()
    try:
        set_tenant(db, org)
        assert current_tenant(db) == org
        db.commit()  # ends the transaction the SET LOCAL belongs to
        # New transaction on the same session/connection: clean slate.
        assert current_tenant(db) is None
        assert "rls leak check node" not in _titles(db)
    finally:
        db.rollback()
        db.close()


def test_a_malformed_setting_is_treated_as_no_tenant(scoped):
    """`current_setting` returning '' or garbage must not open the table."""
    db = scoped()
    try:
        db.execute(text("SELECT set_config(:name, 'not-a-uuid', true)"), {"name": GUC})
        # NULLIF/::uuid would raise on garbage; the policy must not fall open.
        with pytest.raises(Exception):
            db.execute(text("SELECT count(*) FROM content_nodes")).scalar()
    finally:
        db.rollback()
        db.close()


def test_startup_guard_refuses_a_bypassrls_role():
    """D-087: the whole point is failing *before* serving traffic.

    The test DB connects as `postgres` (superuser, BYPASSRLS), which is exactly
    the configuration that must be rejected in production — so no fixture is
    needed to simulate the bad case.
    """
    from app.db.rls import assert_rls_is_effective
    from app.db.session import engine

    with engine.connect() as conn:
        with pytest.raises(RuntimeError) as exc:
            assert_rls_is_effective(conn)
    message = str(exc.value)
    assert "BYPASSRLS" in message or "superuser" in message
    # And it must point at the fix, not just complain.
    assert "SECURITY_REVIEW" in message


def test_startup_guard_accepts_the_restricted_role():
    """The same check must pass for a role that RLS actually applies to."""
    from app.db.rls import assert_rls_is_effective

    engine = _scoped_engine()
    try:
        with engine.connect() as conn:
            assert_rls_is_effective(conn)  # no raise
    finally:
        engine.dispose()
