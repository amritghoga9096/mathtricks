# TESTING GUIDE

**Status:** Phase 35 (security hardening) — last updated 2026-12-08

## Principles

1. **Never claim a test passed unless it was executed** — reports state
   exactly what ran and what was skipped.
2. Critical business logic (rewards, unlocks, sync idempotency) requires
   automated tests before a phase is declared complete.
3. Lint (`ruff`) must be clean on every phase completion.
4. **An assertion must be about the subject, not about whatever else is in the
   database or the harness** — several test bugs this phase were caused by
   asserting over shared state (see `tests/test_admin_mfa_page.py`).

## Running tests

```bash
cd backend
../.venv/bin/ruff check app tests     # lint
../.venv/bin/python -m pytest         # full suite (~2 min, 517 tests)
```

**Database strategy (D-022):**
- No setup needed — tests start an **embedded real PostgreSQL** via the
  `pgserver` package (dev dependency), run Alembic migrations, and execute the
  full integration suite. Teardown is automatic.
- To test against your own PostgreSQL (e.g. the Docker stack):

```bash
export TEST_DATABASE_URL="postgresql+psycopg://mathtricks:mathtricks@localhost:5432/mathtricks"
../.venv/bin/python -m pytest
```

**Redis is not required** for tests: the rate limiter uses its in-memory
backend and `/readyz` reports `redis=error` (shape tests accept both).

**pg_trgm** is unavailable in the embedded PG bundle: migration `0017` skips
creating it there and creates extension + GIN index on CI's Docker PG 18,
where `test_trgm_search_index.py` then *requires* both — the create-branch is
proven in CI, the skip-branch on every local run (D-154). (An earlier version
of this note claimed "text-search tests are marked/skipped accordingly" — no
such tests existed; D-153 removed the claim and added the invariant test.)

**Rate limits are pinned to the in-memory backend in tests (D-143).** The
per-test reset forces `memory`, so a Redis running on your machine — the
`docker compose` stack publishes one on `localhost:6379` — is neither used nor
disturbed. Before D-143 the fixture cleared the memory store while the counters
actually lived in Redis: the suite collapsed into hundreds of 429s on exactly
the machines that follow the local-setup guide, while CI (no Redis) stayed
green. If you ever see mass `rate_limited` failures locally, check
`redis-cli ping` first.

### Running one area

```bash
../.venv/bin/python -m pytest tests/test_admin_mfa_page.py -v
../.venv/bin/python -m pytest tests/test_rls.py tests/test_login_under_rls.py
```

Discrimination check when you change a guard: **remove the guard, confirm the
new test fails, restore it.** A test that never fails proves nothing.

## Test layout (64 files)

| File | Covers |
|---|---|
| `tests/test_health.py` | `/healthz`, `/readyz` contract, request-id propagation |
| `tests/test_errors.py` | error envelope for 404/422/500; no internal leakage |
| `tests/test_ids_and_config.py` | UUIDv7 correctness, settings parsing |
| `tests/test_mfa_rbac.py` / `test_mfa_replay.py` | MFA RBAC + single-use codes (D-101/D-124) |
| `tests/test_mfa_primitive_discipline.py` / `test_mfa_operation_replay.py` | MFA primitives stay internal; operation replay (D-125) |
| `tests/test_admin_mfa_gate.py` | admin login gate honours `REQUIRE_ADMIN_MFA` (D-141) |
| `tests/test_admin_mfa_page.py` | `/admin/mfa` enrolment UI (D-142) |
| `tests/test_lockout_recovery.py` | lockout has an exit (D-127) |
| `tests/test_lockout_backoff.py` | lockout escalates and the owner is notified once (D-147) |
| `tests/test_trgm_search_index.py` | admin-search trgm index exists iff the extension does (D-154) |
| `tests/test_site_account_pages.py` | browser reset-request loop, no existence oracle (D-148); `/login`+`/register` redirect to the app with loop guards (D-151) |
| `tests/test_site_links.py` | every template link resolves + first-boot CMS seed (D-151/D-152) |
| `tests/test_static_assets.py` | vendored assets, no CDN, no `unsafe-eval` (D-093) |
| `tests/test_csp_posture.py` | CSP posture pinned: script-src, inline rules (D-142 follow-up) |
| `tests/test_rls.py` | RLS + startup `BYPASSRLS` guard (D-087) |
| `tests/test_login_under_rls.py` | login path is role-correct under RLS (D-140) |
| `tests/test_rls_route_sweep.py` | route sweep: every surface re-checks RLS (D-140) |
| `tests/test_tenant_isolation.py` | cross-org isolation, org management (Phase 17/18) |

The security review that produced the D-1xx series is in
`SECURITY_REVIEW.md`; its §5 lists what is closed (with the test that proves
it) and what remains open.

## Markers

- `db` — requires reachable PostgreSQL (`TEST_DATABASE_URL`).

## Phase gates (what must pass before approval)

- ruff clean, full suite green, alembic history + offline SQL OK.
- Any new guard ships with a test that fails when the guard is removed.
- CI: ruff → pytest → alembic upgrade on scratch Postgres → build
  (`.github/workflows/backend.yml`), Flutter test job (`.github/workflows/app.yml`).

---

## Manual / local end-to-end testing

Automated tests cover behaviour; this walkthrough covers what a human clicking
through the product sees.

### Start the stack

```bash
cp .env.example .env
docker compose up --build
docker compose exec api alembic upgrade head
# API: http://localhost:8000 · docs: http://localhost:8000/docs · nginx: :8080
```

### Create an admin account (no seed script exists)

```bash
# 1. Register
curl -X POST localhost:8000/api/v1/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"me@test.com","password":"YourStr0ng!Pass","display_name":"Me"}'

# 2. Promote to platform_admin
docker compose exec postgres psql -U mathtricks -d mathtricks \
  -c "INSERT INTO user_roles (id, user_id, role_id)
      SELECT gen_random_uuid(), u.id, '0a000000-0000-7000-8000-000000000002'
      FROM users u WHERE u.email='me@test.com'
      AND NOT EXISTS (SELECT 1 FROM user_roles r WHERE r.user_id=u.id);"
```

Then sign in at `http://localhost:8000/admin/login`.

### Two-factor enrolment walkthrough (D-141/D-142)

1. Sidebar **Two-factor** → *Set up two-factor authentication*.
2. Add the setup key to Google Authenticator / Authy (or paste the `otpauth`
   URI), enter the six-digit code → **Enable**.
3. A wrong code must show *"Setup started, not confirmed"* — not "Not enabled"
   (the pending key is still there).
4. Log out, sign in again → the code challenge appears.
5. With `.env` set to `REQUIRE_ADMIN_MFA=true` and `docker compose restart
   api`, an admin **without** MFA is refused with a message that points back at
   `/admin/mfa`.
6. On an enrolled account, *Set up* again answers **409 already enabled**;
   turning it off requires a **fresh** code (the enabling one is spent).

### Restore rehearsal (D-086)

```bash
./scripts/restore_rehearsal.sh
# dumps, restores into a fresh database, compares row counts,
# verifies RLS policies (12) and partial indexes (3). Exit 0 = OK.
```

Needs the Docker stack (it takes a dump from the live database).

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
