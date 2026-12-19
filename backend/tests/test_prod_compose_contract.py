"""D-155: the prod compose must keep the two database roles apart.

`docker-compose.prod.yml` shares one image anchor between `migrate` and the
API containers, and the anchor carries `env_file: .env`. Before D-155 the
`migrate` service had no `DATABASE_URL` of its own, so it inherited the app's
— which must be `mathtricks_app` (D-087: the app may not hold DDL), while
alembic needs exactly the DDL the app role is denied. The first *new*
migration after a correct `.env` would have failed, and `.env.example`'s
claim that `POSTGRES_OWNER_PASSWORD` is "for the migrate service" was true
nowhere.

Three invariants, all read from the file as text (no Docker in CI):

1. every `DATABASE_URL` literal in the compose file lives inside the
   `migrate` service's block — the API, worker and beat must inherit the
   `.env` value rather than pinning their own;
2. that migrate block uses `${POSTGRES_OWNER_PASSWORD}` (the variable
   `.env.example` documents for it) and names `mathtricks_owner`;
3. the migrate block repeats the anchor's `ENVIRONMENT`/`DEBUG`/
   `DOCS_ENABLED` overrides — YAML merge keys replace, they do not deep
   merge, so a local `environment:` key silently drops them otherwise.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
COMPOSE = REPO_ROOT / "docker-compose.prod.yml"
ENV_EXAMPLE = REPO_ROOT / ".env.example"


def _service_block(text: str, service: str) -> str:
    """The lines of one 2-space-indented service, from its name to the next
    service or top-level key."""
    lines = text.splitlines()
    start = next(
        i for i, ln in enumerate(lines) if ln.startswith(f"  {service}:")
    )
    end = len(lines)
    for i in range(start + 1, len(lines)):
        ln = lines[i]
        if not ln.strip():
            continue
        at_two_spaces = ln.startswith("  ") and not ln.startswith("   ")
        at_top_level = not ln.startswith(" ")
        if at_two_spaces or at_top_level:
            end = i
            break
    return "\n".join(lines[start:end])


def test_every_database_url_literal_lives_in_the_migrate_service() -> None:
    text = COMPOSE.read_text()
    migrate = _service_block(text, "migrate")
    occurrences = [
        i for i, ln in enumerate(text.splitlines()) if "DATABASE_URL" in ln
    ]
    assert occurrences, "compose no longer mentions DATABASE_URL at all?"
    migrate_lines = set(
        i
        for i, ln in enumerate(migrate.splitlines())
        if "DATABASE_URL" in ln
    )
    # The occurrences must be *inside* the migrate block: count them in the
    # full text and in the block; equal counts means nobody else pins a URL.
    assert len(occurrences) == len(migrate_lines), (
        "DATABASE_URL appears outside the migrate service — api/worker/beat "
        "must inherit it from .env (the app-role URL), not pin their own"
    )


def test_migrate_connects_as_the_owner_with_the_documented_variable() -> None:
    migrate = _service_block(COMPOSE.read_text(), "migrate")
    assert "mathtricks_owner" in migrate, "migrate must connect as the owner"
    assert "${POSTGRES_OWNER_PASSWORD}" in migrate, (
        "the owner password must come from the variable .env.example "
        "documents as being for the migrate service"
    )
    # Not the app role: alembic needs DDL that role must never hold.
    assert "mathtricks_app" not in migrate


def test_migrate_repeats_the_anchor_environment_overrides() -> None:
    # YAML merge keys replace the anchor's `environment:` wholesale; without
    # these repeats the migrate job would fall back to ENVIRONMENT=local.
    migrate = _service_block(COMPOSE.read_text(), "migrate")
    assert "ENVIRONMENT: production" in migrate
    assert 'DEBUG: "false"' in migrate
    assert 'DOCS_ENABLED: "false"' in migrate


def test_env_example_defines_both_role_variables() -> None:
    env = ENV_EXAMPLE.read_text()
    assert "POSTGRES_OWNER_PASSWORD=" in env
    assert any(ln.startswith("DATABASE_URL=") for ln in env.splitlines())
    # The documented intent that D-155 makes true in this file: this password
    # exists for the migrate service, not for the app.
    assert "for the `migrate` service" in env


def test_beat_schedule_lands_on_the_writable_tmpfs() -> None:
    """D-156: beat runs on a read-only rootfs; its default schedule file
    (`celerybeat-schedule` in the workdir) made it crash-loop with EROFS.
    The schedule must be pointed at /tmp — the one writable path — rather
    than read_only being weakened."""
    beat = _service_block(COMPOSE.read_text(), "beat")
    assert "read_only: true" in beat, "beat must stay read-only"
    assert "--schedule=/tmp/" in beat, (
        "celery beat must write its schedule on the tmpfs, not the "
        "read-only workdir"
    )


def test_celery_services_disable_the_image_http_healthcheck() -> None:
    """D-157: the image HEALTHCHECK curls `localhost:8000/healthz` — true
    only for uvicorn. Celery worker and beat serve no HTTP, so inheriting it
    reports a permanent red and makes DEPLOYMENT's "everything healthy"
    criterion unmeetable. Both services must opt out explicitly; `ps` then
    shows no health for them instead of a lie."""
    text = COMPOSE.read_text()
    for service in ("worker", "beat"):
        block = _service_block(text, service)
        assert "healthcheck:" in block, f"{service} must override the healthcheck"
        assert "disable: true" in block, (
            f"{service} must disable the image's HTTP healthcheck, not "
            f"inherit it"
        )
