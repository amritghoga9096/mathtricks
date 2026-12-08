# TESTING GUIDE

**Status:** Phase 3 (base setup) — last updated 2026-12-08

## Principles

1. **Never claim a test passed unless it was executed** — reports state
   exactly what ran and what was skipped.
2. Critical business logic (rewards, unlocks, sync idempotency) requires
   automated tests before a phase is declared complete.
3. Lint (`ruff`) must be clean on every phase completion.

## Running tests

```bash
cd backend
../.venv/bin/ruff check .          # lint
../.venv/bin/python -m pytest      # full suite
```

**Database strategy (D-022):**
- No setup needed — tests start an **embedded real PostgreSQL** via the
  `pgserver` package (dev dependency), run Alembic migrations, and execute
  the full integration suite. Teardown is automatic.
- To test against your own PostgreSQL (e.g. the Docker stack):

```bash
export TEST_DATABASE_URL="postgresql+psycopg://mathtricks:mathtricks@localhost:5432/mathtricks"
../.venv/bin/python -m pytest
```

**Redis is not required** for tests: the rate limiter uses its in-memory
backend and `/readyz` reports `redis=error` (shape tests accept both).

**pg_trgm** is unavailable in the embedded PG bundle — text-search tests
(Phase 6+) are marked/skipped accordingly and run on the Docker PG 18.

## Test layout (grows per phase)

| File | Covers |
|---|---|
| `tests/test_health.py` | `/healthz`, `/readyz` contract, request-id propagation |
| `tests/test_errors.py` | error envelope for 404/422/500; no internal leakage |
| `tests/test_ids_and_config.py` | UUIDv7 correctness, settings parsing |

## Markers

- `db` — requires reachable PostgreSQL (`TEST_DATABASE_URL`).

## Phase gates (what must pass before approval)

- Phase 3: ruff clean, unit suite green, alembic history + offline SQL OK.
- Later phases add: service-layer tests, sync/idempotency tests (Phase 9/12),
  auth flows (Phase 4), unlock-bypass attempts (Phase 7), duplicate-reward
  tests (Phase 8), tenant isolation (Phase 17/18).

## CI (Phase 19 wiring)

GitHub Actions: ruff → pytest → alembic upgrade on scratch Postgres →
build. Flutter test job added in Phase 10.

---

## Flutter app (`app/`) — Phase 10

Run on a machine with Flutter **3.50.2** (the authoring environment had
no Flutter SDK / pub.dev access, so these are NOT pre-run):

```bash
cd app
flutter create --platforms=android,ios,web --org com.mathtricks \
  --project-name mathtricks_app .      # platform folders only
flutter pub get                        # commit the resulting pubspec.lock
dart run build_runner build --delete-conflicting-outputs
flutter analyze
flutter test                           # auth flow / cubit / router tests (test/)
```

If `pub get` reports an SDK conflict, adjust only the reported
constraint to the nearest working verified version and record the
resolved set via `pubspec.lock` (SYSTEM_ARCHITECTURE §2.4 policy — no
invented versions).
