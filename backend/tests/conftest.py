"""Shared fixtures.

Test database strategy:
- If TEST_DATABASE_URL is set → use that PostgreSQL (dev machine / CI).
- Otherwise start an embedded PostgreSQL via `pgserver` (PyPI) so the FULL
  suite (migrations + integration tests) runs even without Docker.
- Redis is not required: rate limiter falls back to memory, /readyz reports
  redis=error (shape tests tolerate both states).
"""

import atexit
import os
import tempfile
from pathlib import Path

# Environment must be set BEFORE any app module reads settings.
os.environ.setdefault("ENVIRONMENT", "local")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-local-tests-only")
os.environ.setdefault("EMAIL_BACKEND", "log")
os.environ.setdefault("GOOGLE_CLIENT_IDS", "")
# D-145: the field default is True (pinned in test_admin_mfa_gate). The suite
# runs with it off so the ordinary fixtures are not all forced through MFA;
# the tests that care about the policy turn it on explicitly, which is the
# only way to tell "the policy holds" from "the suite happens to allow it".
os.environ.setdefault("REQUIRE_ADMIN_MFA", "false")

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _setup_test_database() -> str | None:
    explicit = os.environ.get("TEST_DATABASE_URL")
    if explicit:
        return explicit
    try:
        import pgserver

        pgdata = tempfile.mkdtemp(prefix="mathtricks_pg_")
        server = pgserver.get_server(pgdata)
        atexit.register(server.cleanup)
        # pgserver exposes a unix socket living inside pgdata
        return f"postgresql+psycopg://postgres@/postgres?host={pgdata}"
    except Exception:  # noqa: BLE001 — fall back to skip-DB mode
        return None


TEST_DB_URL = _setup_test_database()
DB_AVAILABLE = TEST_DB_URL is not None

if DB_AVAILABLE:
    os.environ["DATABASE_URL"] = TEST_DB_URL

    from app.core.config import get_settings

    get_settings.cache_clear()

    def _run_migrations() -> None:
        from alembic.config import Config

        from alembic import command

        cfg = Config(str(BACKEND_DIR / "alembic.ini"))
        cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
        command.upgrade(cfg, "head")

    _run_migrations()

import pytest  # noqa: E402

requires_db = pytest.mark.skipif(
    not DB_AVAILABLE, reason="no PostgreSQL available (set TEST_DATABASE_URL)"
)


@pytest.fixture(scope="session")
def app():
    from app.main import create_app

    return create_app()


@pytest.fixture()
def client(app):
    from fastapi.testclient import TestClient

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def _reset_rate_limits():
    """Each test gets a clean rate-limit window, on the memory backend.

    The backend is **pinned**, not merely reset. `_resolve_backend` prefers
    Redis whenever one answers its ping, and a developer machine running
    `docker compose up` always has one (redis:8-alpine is published on
    localhost:6379). Clearing only `._memory._hits` then clears the wrong
    store: the counters live in Redis, survive between tests and between
    runs, and the shared `testserver` IP budget burns after a handful of
    logins. The symptom is a suite that collapses into hundreds of 429s on
    that machine while CI (no Redis) stays green -- reproduced exactly, and
    the developer's own run failed identically.

    `reset_backend_cache()` alone is not enough: it re-resolves, and the next
    resolution finds the same reachable Redis.
    """
    from app.core import ratelimit

    ratelimit.reset_backend_cache()
    ratelimit._backend = "memory"  # never probe a dev machine's real Redis
    ratelimit._memory._hits.clear()
    yield
    ratelimit._memory._hits.clear()
    ratelimit.reset_backend_cache()
    ratelimit._backend = "memory"


@pytest.fixture()
def db_session():
    """Direct DB session for test setup/verification."""
    from app.db.session import SessionLocal

    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
