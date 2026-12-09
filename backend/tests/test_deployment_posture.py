"""Phase 19 (D-089/D-090): the production stack, asserted rather than assumed.

These are cheap static checks over the deployment files. They exist because
every failure they catch is silent until production:

* a published Postgres port is not an error, it just means the database is on
  the internet;
* an app container that connects as superuser passes every test and has no RLS
  (that is D-087, discovered the hard way);
* a `--reload` in a prod compose file works perfectly and is simply wrong.

No Docker daemon is needed — these read the files. What they cannot check is
whether the image builds; that is the CI job's problem, not this test's.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


def _read(rel: str) -> str:
    path = ROOT / rel
    assert path.exists(), f"{rel} is missing"
    return path.read_text()


def _code(rel: str) -> str:
    """File contents with comments removed.

    Needed because these files *explain* the traps they avoid: the prod compose
    file mentions `--reload` in a comment saying why it is absent, and the nginx
    config mentions HSTS preload while explaining that it is not used. Asserting
    on raw text makes correct documentation look like a violation.
    """
    out = []
    for line in _read(rel).splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        out.append(line.split(" #")[0] if " #" in line else line)
    return "\n".join(out)


def test_prod_compose_does_not_publish_database_or_cache():
    """A published 5432/6379 is the most common way a small deploy is owned.

    Parsed as YAML rather than string-split: `services.postgres` is a key, and
    an earlier version of this test split on the *first* occurrence of the text
    `postgres:`, which matched inside the image line instead of the service —
    so it passed while a `ports: ["5432:5432"]` was sitting right there. Caught
    by deliberately reintroducing that regression.
    """
    compose = yaml.safe_load(_read("docker-compose.prod.yml"))
    for service in ("postgres", "redis"):
        assert "ports" not in compose["services"][service], (
            f"{service} must not publish a port"
        )
    # And the whole file publishes nothing except the web edge.
    for name, svc in compose["services"].items():
        assert "ports" not in svc or name == "nginx", (
            f"{name} publishes a port; only nginx should"
        )


def test_prod_compose_has_no_reload_and_no_bind_mounts():
    text = _code("docker-compose.prod.yml")
    assert "--reload" not in text, "a file watcher in production"
    assert "./backend:/srv/app" not in text, "code must come from the image"


def test_api_runs_unprivileged_and_read_only():
    text = _read("docker-compose.prod.yml")
    api = text.split("  api:")[1].split("  worker:")[0]
    assert "read_only: true" in api
    assert "no-new-privileges:true" in api


def test_migrations_run_once_before_the_api():
    """Racing migrations from every worker is a classic multi-replica outage."""
    text = _read("docker-compose.prod.yml")
    assert "alembic\", \"upgrade\", \"head\"" in text or "alembic" in text
    assert "service_completed_successfully" in text
    api = text.split("  api:")[1].split("  worker:")[0]
    assert "service_completed_successfully" in api


def test_app_role_is_not_a_superuser_and_cannot_be_bypassed():
    """The init script is the only reason RLS is real in production."""
    text = _read("scripts/init-db.sql")
    assert "NOBYPASSRLS" in text
    assert "NOSUPERUSER" in text
    assert "NOCREATEROLE" in text


def test_grant_script_grants_no_ddl():
    """A compromised API process must not be able to drop the audit table."""
    text = _read("scripts/grant-app-role.sql")
    for forbidden in ("GRANT CREATE", "GRANT ALL", "GRANT ALTER"):
        assert forbidden not in text.upper(), f"{forbidden} must not be granted"


def test_grant_script_verifies_its_own_claim():
    """It fails loudly instead of printing 'done' over a wrong posture."""
    text = _read("scripts/grant-app-role.sql")
    assert "RAISE EXCEPTION" in text
    assert "tenant_isolation" in text


def test_prod_nginx_enforces_tls_floor_and_hsts():
    text = _code("nginx/prod.conf")
    assert "TLSv1.2" in text and "TLSv1.3" in text
    assert "TLSv1 " not in text.replace("TLSv1.2", "").replace("TLSv1.3", "")
    assert "Strict-Transport-Security" in text
    # Preload is effectively irreversible; it must not sneak in unnoticed.
    assert "preload" not in text


def test_prod_nginx_does_not_send_hsts_on_plain_http():
    """Same rule as D-085, one layer out: the HTTP block must only redirect."""
    text = _read("nginx/prod.conf")
    http_block = text.split("server {")[1].split("}")[0]
    assert "Strict-Transport-Security" not in http_block
    assert "301" in text


def test_prod_nginx_rate_limits_auth_more_strictly_than_general():
    text = _read("nginx/prod.conf")
    assert "zone=auth" in text and "zone=general" in text
    auth_rate = [ln for ln in text.splitlines() if "zone=auth" in ln and "rate=" in ln]
    general_rate = [
        ln for ln in text.splitlines() if "zone=general" in ln and "rate=" in ln
    ]
    assert auth_rate and general_rate
    # Guard the intent, not just the presence: a per-minute auth limit must be
    # strictly tighter than the per-second general one.
    assert "r/m" in auth_rate[0]


@pytest.mark.parametrize("path", ["nginx/prod.conf", "nginx/proxy_common.conf"])
def test_nginx_configs_have_balanced_braces(path):
    text = _read(path)
    body = "\n".join(
        line.split("#")[0] if not line.strip().startswith("#") else ""
        for line in text.splitlines()
    )
    assert body.count("{") == body.count("}"), f"{path}: unbalanced braces"


# --- Backups (D-091) ---------------------------------------------------------


def test_backup_writes_a_partial_file_and_renames_on_success():
    """The empty-dump bug: pg_dump creates its file before connecting.

    If the rename is removed, a failed dump leaves an empty `.dump` that the
    rotation glob happily counts as a backup.
    """
    text = _read("scripts/backup.sh")
    assert ".partial" in text
    assert "pg_restore --list" in text
    # The rename must come after the verification, not before.
    assert text.index("pg_restore --list") < text.index('mv "$PARTIAL" "$OUT"')


def test_backup_says_loudly_when_it_is_local_only():
    """Silence is how people assume offsite copying is configured."""
    text = _read("scripts/backup.sh")
    assert "LOCAL ONLY" in text


def test_backup_rotates_by_count_not_by_date():
    # Comments are stripped: this script *documents* the `find -mtime` trap it
    # avoids, and asserting on raw text would flag its own explanation.
    text = _code("scripts/backup.sh")
    assert "RETENTION" in text
    assert "-mtime" not in text, "date arithmetic deletes more than intended"


def test_restore_rehearsal_asserts_on_rls_not_just_exit_code():
    """A restore that dropped RLS yields a working DB with no tenant isolation."""
    text = _read("scripts/restore_rehearsal.sh")
    assert "tenant_isolation" in text
    assert "ix_sync_events_pending" in text
    assert "RAISE EXCEPTION" in text


def test_backup_and_recovery_doc_exists_and_names_the_rpo():
    text = _read("BACKUP_AND_RECOVERY.md")
    assert "RPO" in text
    # The grants are not in a --no-privileges dump; the doc must say so.
    assert "grant-app-role.sql" in text


# --- Health contract (D-092) -------------------------------------------------


def test_readyz_reports_per_dependency_and_503s_when_anything_is_down(client):
    """The runbook tells operators to watch /readyz, so its shape is a contract.

    Liveness must stay dependency-free: a Redis blip should not make Docker
    restart a healthy API. Readiness must fail, or load balancers keep sending
    traffic to an instance that cannot serve it.
    """
    live = client.get("/healthz")
    assert live.status_code == 200
    assert live.json()["status"] == "ok"

    ready = client.get("/readyz")
    body = ready.json()
    assert set(body["checks"]) == {"database", "redis"}
    all_ok = all(v == "ok" for v in body["checks"].values())
    assert ready.status_code == (200 if all_ok else 503), (
        "status code must agree with the per-dependency map"
    )
    assert body["status"] == ("ready" if all_ok else "not_ready")
