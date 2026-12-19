# PHASE PROGRESS

**Current phase:** Phase 16 — Notifications & account flows ✅ IMPLEMENTED (backend 167 passed; app account flows added, awaiting local run) → ⏳ awaiting phase approval
**Last completed:** Phase 14 — Gamification UI ✅ APPROVED (D-049 sign-off; analyze clean, 64/64 tests, D-055)
**Last updated:** 2026-12-08

---

## Phase 0 — Product Discovery ✅ COMPLETED

### Objective
Understand target audience, core experience, progression, gamification,
offline requirements, monetization, multi-tenancy and launch requirements —
without writing application code.

### Completed tasks
- [x] Repository inspected — greenfield project (empty repo + README only)
- [x] Primary target audience confirmed (D-001)
- [x] Core loop decided: hybrid levels + free practice (D-002)
- [x] Monetization priority decided: ads → subscriptions → products (D-003)
- [x] Multi-tenancy sequencing decided: schema-first, features in Phase 17 (D-004)
- [x] Launch platform sequence decided: Android + Web first, iOS later (D-005)
- [x] MVP scope decided: Lean MVP (D-006)
- [x] PROJECT_VISION.md created
- [x] PROJECT_DECISIONS.md created
- [x] PHASE_PROGRESS.md created

### Files created
- `README.md` (pre-existing)
- `PROJECT_VISION.md`
- `PROJECT_DECISIONS.md`
- `PHASE_PROGRESS.md`

### Files modified
- (none)

### Database changes
- None (Phase 0 only)

### API changes
- None (Phase 0 only)

### Tests performed
- N/A — no application code in Phase 0

### Security considerations
- None yet (documented requirements only)

### Known issues
- None

### Pending work
- Remaining Phase 0 outputs to finalise during Phase 1 handoff:
  - Detailed user journey mapping
  - Open-questions list (any late discoveries appended to decisions)

### User approvals
| # | Decision | Approval |
|---|---|---|
| D-001 | Primary audience: exam aspirants, usable by all | ✅ Approved |
| D-002 | Hybrid core loop (levels + free practice) | ✅ Approved |
| D-003 | Monetization: ads → subscriptions → products | ✅ Approved |
| D-004 | Multi-tenancy: schema first, features Phase 17 | ✅ Approved |
| D-005 | Launch: Android + Web first, iOS later | ✅ Approved |
| D-006 | Lean MVP scope | ✅ Approved |
| D-007 | Phase 0 completion → proceed to Phase 1 | ✅ Approved |

---

## Next proposed phase

### Phase 1 — System Architecture and Technical Planning
Prepare: system architecture, Flutter architecture, FastAPI architecture,
admin architecture, website architecture, database strategy, offline-first
architecture, sync architecture, auth design, security design, multi-tenant
design, deployment architecture.

**Output:** architecture documents, technology decisions (version-verified,
pinned), approved project structure. No application code.

---

## Phase 1 — System Architecture and Technical Planning ✅ COMPLETED

### Objective
Produce the full architecture: system, Flutter, FastAPI, admin, website,
database strategy, offline/sync design, auth, security, multi-tenancy,
deployment — with verified, pinned technology versions.

### Completed tasks
- [x] Deployment context decided — single VPS + Docker Compose (D-008)
- [x] Language scope decided — English only MVP, translation-ready schema (D-009)
- [x] All backend/infra versions verified against PyPI/GitHub/npm (2026-12-08) and pinned (D-010)
- [x] Background job evaluation — arq rejected (maintenance-only), Celery 5.7.0 chosen (D-011)
- [x] PostgreSQL major version chosen — 18, not 19 (D-012)
- [x] Offline local DB chosen — Drift 2.35.4 (D-013)
- [x] Flutter stable verified — 3.50.2; Dart package pinning policy documented
- [x] `SYSTEM_ARCHITECTURE.md` created (overview, stack, backend/Flutter/admin
      architecture, DB strategy, auth, security, multi-tenant, deployment,
      observability, approved project structure)
- [x] `OFFLINE_SYNC_DESIGN.md` created (local stores, download packages,
      event model, sync engine, conflict rules, provisional vs confirmed,
      reward security, testing matrix)
- [x] `PROJECT_DECISIONS.md` appended (D-008 … D-014)
- [x] `PHASE_PROGRESS.md` updated

### Files created
- `SYSTEM_ARCHITECTURE.md`
- `OFFLINE_SYNC_DESIGN.md`

### Files modified
- `PROJECT_DECISIONS.md` (D-008 … D-014 appended)
- `PHASE_PROGRESS.md`

### Database changes
- None (design only; ER design is Phase 2)

### API changes
- Sync endpoint *sketches* documented in OFFLINE_SYNC_DESIGN.md §4 —
  contracts finalised in Phase 9. No implementation.

### Tests performed
- N/A — documentation phase, no application code.
- Verification performed: version checks against PyPI JSON API, npm
  registry, GitHub tags/releases (recorded in D-010 with dates).

### Security considerations
- Security architecture defined (SYSTEM_ARCHITECTURE.md §8): Argon2id,
  rotating refresh tokens with reuse detection, TOTP MFA for admin,
  idempotency on critical POSTs, signed download URLs, AES-256-GCM vault,
  tenant RLS as defense-in-depth, threat model gate before production.

### Known issues
- Dart package exact versions not yet pinned (by design — Phase 10 pub
  resolution; documented policy, no invented numbers).
- PG 19 / provider selection deferred to Phase 19 (documented).

### Pending work
- Phase 1 approval → Phase 2.

### User approvals
| # | Decision | Approval |
|---|---|---|
| D-008 | Single VPS + Docker Compose | ✅ Approved (deferred to recommendation) |
| D-009 | English only for MVP | ✅ Approved |
| D-010 | Pinned verified technology stack | ✅ Approved |
| D-011 | Celery 5.7.0 (arq rejected) | ✅ Approved (with stack) |
| D-012 | PostgreSQL 18 | ✅ Approved (with stack) |
| D-013 | Drift for offline SQLite | ✅ Approved (with stack) |
| D-014 | Phase 1 completion → proceed to Phase 2 | ⏳ Awaiting approval |

---

## Next proposed phase

### Phase 2 — Database Design
Design: ER diagram; users, roles, permissions, organizations, categories,
topics, questions, levels, attempts, progress, rewards, XP/coin ledgers,
achievements, missions, subscriptions, purchases, products, ads, CMS, SEO,
notifications, analytics, audit logs, offline sync events, content versions,
tenant relationships — with indexes, constraints, relationships and
Alembic migration strategy.

**Gate:** no backend implementation in this phase; design documents only
(`DATABASE_SCHEMA.md` + ER diagram), approved before Phase 3.

---

## Phase 2 — Database Design ✅ COMPLETED

### Objective
Design the complete data model — ER diagrams, all spec entities, indexes,
constraints, tenant columns, sync/idempotency tables and the Alembic
migration strategy — without implementing the backend.

### Completed tasks
- [x] Content hierarchy decided — flexible `content_nodes` tree (D-015)
- [x] Global conventions fixed (UUID v7 PKs, timestamptz, money in minor
      units, JSONB configs, append-only ledgers, Alembic-only DDL)
- [x] `DATABASE_SCHEMA.md` created covering:
  - identity/access (users, OAuth identities, hashed rotating refresh
    tokens, roles/permissions RBAC)
  - organizations + org_members (schema-first tenancy, D-004)
  - content engine (flexible tree, questions, versions, download packages)
  - levels, prerequisites, sessions, attempts, level progress
  - gamification (XP/coin ledgers with `UNIQUE(event_id)` no-double-reward
    guard, badges, achievements, streaks, missions, challenges, leaderboards)
  - monetization schema (plans, subscriptions, products, purchases, ad
    placements/events with server verification — features still phased per
    D-006)
  - CMS/SEO/blog/FAQ/nav/redirects, media assets
  - notifications, analytics events, audit logs
  - offline sync (`sync_events` UNIQUE(user_id, event_id), `sync_state`)
  - platform admin (feature flags, AES-256-GCM secrets vault, settings,
    store listings/assets)
- [x] 3 mermaid ER diagrams included
- [x] Indexing strategy, RLS defense-in-depth plan, Alembic
      expand→contract migration strategy documented
- [x] `PROJECT_DECISIONS.md` appended (D-015, D-016)
- [x] `PHASE_PROGRESS.md` updated

### Files created
- `DATABASE_SCHEMA.md`

### Files modified
- `PROJECT_DECISIONS.md` (D-015, D-016 appended)
- `PHASE_PROGRESS.md`

### Database changes
- Design-only. No SQL executed, no migrations created (Phase 3 implements
  `alembic init` + first revision).

### API changes
- None.

### Tests performed
- N/A — documentation phase.
- Verification: schema coverage checked against spec §12.4–12.6, §7, §9,
  §13; idempotency unique constraints cross-referenced with
  OFFLINE_SYNC_DESIGN.md.

### Security considerations
- Refresh tokens stored hashed with family revocation; Argon2id hashes;
  secrets vault stores ciphertext only with external master key; audit and
  analytics append-only; RLS for tenant defense-in-depth; money as BIGINT.

### Known issues
- pg_trgm extension + RLS policies were planned (Phase 3/17) as "not yet
  executable" — both since shipped: RLS policies are on every tenant table
  (D-067 onward), and pg_trgm arrives with migration 0017 (D-154),
  availability-conditional so the embedded bundle still runs.
- Analytics monthly partitioning deferred until volume requires it
  (documented in schema §8).

### Pending work
- Phase 2 approval (D-016) → Phase 3.

### User approvals
| # | Decision | Approval |
|---|---|---|
| D-015 | Flexible content tree (`parent_id` + `type`) | ✅ Approved |
| D-016 | Phase 2 completion → proceed to Phase 3 | ⏳ Awaiting approval |

---

## Next proposed phase

### Phase 3 — Development Environment and Backend Foundation
Set up: Git repository hygiene, Python environment, FastAPI project
skeleton, PostgreSQL, Redis, Docker Compose, environment configuration
(`.env.example`), Nginx dev config, logging, health checks, API
documentation, first Alembic migration, base test setup — all verified
locally. **First phase that writes application code (with approval).**

---

## Phase 3 — Development Environment and Backend Foundation ✅ COMPLETED

### Objective
First code phase: runnable backend foundation — FastAPI skeleton,
config/logging/errors, DB+Redis clients, health checks, Alembic +
first migration, Docker Compose stack, lint/test baseline.

### Completed tasks
- [x] Monorepo structure decided (D-017); implementation notes recorded (D-018)
- [x] `.gitignore` (secrets/build artifacts excluded; lockfiles committed)
- [x] `.env.example` — all safe placeholders, no real secrets
- [x] `backend/requirements.txt` — all Phase 1 verified versions pinned
- [x] `backend/requirements-dev.txt` (pytest 9.2.0, ruff 0.17.6)
- [x] `backend/pyproject.toml` — ruff + pytest config, `db` marker
- [x] App package: config (pydantic-settings), structured logging,
      error envelope (404/422/500, no internal leakage), UUIDv7 helper,
      SQLAlchemy engine/session, Redis client, Celery app, app factory
      with request-id middleware + CORS
- [x] Health endpoints: `/healthz` (liveness), `/readyz` (DB+Redis, 503 on
      failure), `/api/v1/ping`
- [x] Alembic wired (env.py from settings) + migration `0001`
      (organizations + users, lower(email) unique index)
- [x] `backend/Dockerfile` (python:3.14-slim, non-root, healthcheck)
- [x] `docker-compose.yml` (postgres:18, redis:8-alpine, minio, api,
      worker, beat, nginx) + `nginx/dev.conf`
- [x] Docs: `ENVIRONMENT_SETUP.md`, `TESTING_GUIDE.md`, `README.md` rewritten
- [x] `PROJECT_DECISIONS.md` (D-017…D-019), `PHASE_PROGRESS.md` updated

### Files created
`.gitignore`, `.env.example`, `docker-compose.yml`, `nginx/dev.conf`,
`backend/Dockerfile`, `backend/requirements.txt`,
`backend/requirements-dev.txt`, `backend/pyproject.toml`,
`backend/alembic.ini`, `backend/alembic/env.py`,
`backend/alembic/script.py.mako`,
`backend/alembic/versions/0001_create_users_and_organizations.py`,
`backend/app/{main.py, __init__.py}`,
`backend/app/core/{config,logging,errors,ids,__init__}.py`,
`backend/app/db/{base,session,redis,__init__}.py`,
`backend/app/db/models/{user,organization,__init__}.py`,
`backend/app/api/{health,router,__init__}.py`,
`backend/app/workers/{celery_app,__init__}.py`,
`backend/tests/{conftest,test_health,test_errors,test_ids_and_config,__init__}.py`,
`ENVIRONMENT_SETUP.md`, `TESTING_GUIDE.md`, `README.md` (rewritten)

### Files modified
- `PROJECT_DECISIONS.md`, `PHASE_PROGRESS.md`

### Database changes
- Migration `0001`: `organizations` + `users` tables (Phase 2 §2.1/§2.5).
  Remaining tables arrive incrementally with their phases (D-018).

### API changes
- `GET /healthz`, `GET /readyz`, `GET /api/v1/ping` implemented with the
  standard error envelope and `X-Request-ID` propagation.

### Tests performed (executed 2026-12-08)
1. `ruff check .` → **All checks passed** (2 auto-fixed import orders)
2. `pytest` → **14 passed, 1 skipped** (skip = `db`-marked readiness test,
   requires `TEST_DATABASE_URL` — by design)
3. `alembic history` → `<base> -> 0001 (head)`
4. `alembic upgrade head --sql` (offline) → valid PostgreSQL DDL emitted
5. `from app.main import app` → boot OK, 5 routes

**Not executed here (sandbox has no Docker/PostgreSQL/Redis; apt mirrors
blocked):** `docker compose up`, live `alembic upgrade head`, readyz=200.
These run on the dev machine per `ENVIRONMENT_SETUP.md` §2 — not claimed
as passed.

### Security considerations
- `.env` git-ignored; `.env.example` placeholders only; non-root Docker
  user; error handler verified to not leak tracebacks/secrets (test
  `test_unhandled_error_does_not_leak_internals`); CORS from config;
  request-id audit trail.

### Known issues
- Deprecation warning from fastapi TestClient (`httpx2` note from
  upstream) — harmless, revisit on next FastAPI bump.
- `minio/minio:latest` unpinned (Docker Hub unreachable from sandbox) —
  pin exact RELEASE tag on first local pull (noted in compose file).
- Sandbox Python is 3.11 (floor) while production image is 3.14 — both
  within pinned dependency support range.

### Pending work
- Phase 3 approval (D-019) → Phase 4.
- Dev-machine verification of the Docker stack (ENVIRONMENT_SETUP.md §2).

### User approvals
| # | Decision | Approval |
|---|---|---|
| D-017 | Monorepo | ✅ Approved |
| D-018 | Implementation notes (incremental migrations, email index, uuid7, sandbox limits) | ✅ Recorded with phase |
| D-019 | Phase 3 completion → proceed to Phase 4 | ⏳ Awaiting approval |

---

## Next proposed phase

### Phase 4 — Authentication and Security Foundation
Implement: email/password auth, Google/Apple sign-in (server-side
verification), email verification, password reset, access + rotating
refresh tokens with reuse detection, session management, admin auth,
RBAC, TOTP MFA, audit logging, rate limiting — each flow verified with
tests before approval.

---

## Phase 4 — Authentication and Security Foundation ✅ COMPLETED

### Objective
Security core: full auth flows, token lifecycle with reuse detection,
admin auth + TOTP MFA, RBAC with seeded roles/permissions, audit logging,
rate limiting — all verified with executed tests.

### Completed tasks
- [x] Apple Sign-In deferred to iOS phase (D-020); Google implemented
      with real RS256/JWKS verification (fetcher injectable for tests)
- [x] Email/password register, login, email verification (single-use
      tokens, 24h), resend with enumeration guard
- [x] Password reset (1h tokens) — resets revoke ALL sessions
- [x] Argon2id hashing + timing-similar dummy verify on unknown emails
- [x] JWT access tokens (15 min, iss/aud/typ validated) + opaque rotating
      refresh tokens (SHA-256 at rest, 30d, family reuse detection →
      whole-family revocation; access tokens checked against live family
      per request — instant revocation)
- [x] Session management: list sessions, revoke one, logout, logout-all
- [x] Admin login flow — privileged roles blocked from student login;
      MFA challenge (TOTP) with pending token; `REQUIRE_ADMIN_MFA` flag
- [x] MFA setup/enable/disable — TOTP secrets AES-256-GCM encrypted
- [x] RBAC: roles/permissions/role_permissions/user_roles tables + idempotent
      seed (7 roles, 13 permissions, least-privilege mappings);
      `require_roles` / `require_privileged` / `require_permission` deps
- [x] Audit logging — append-only, independent transaction (survives
      request rollback); 15+ security actions recorded
- [x] Rate limiting — Redis-backed with in-memory fallback, per-IP buckets
- [x] Pluggable email: `log` (dev) / `smtp` (real transport)
- [x] `scripts/create_admin.py` — interactive password, never argv
- [x] Migration `0002` (auth tables, RBAC, audit, MFA columns + seeds)
- [x] `.env.example` extended (auth + email settings)
- [x] Test infrastructure: embedded real PostgreSQL via `pgserver` (D-022)
- [x] Docs updated: decisions, progress, TESTING_GUIDE, README

### Files created
- `backend/app/core/{security.py, ratelimit.py, exceptions.py}`
- `backend/app/modules/{auth/{schemas,repositories,service,router,deps,google}.py, email/sender.py, audit/service.py}`
- `backend/app/db/models/auth.py` (refresh tokens, identities, auth tokens, RBAC, audit)
- `backend/alembic/versions/0002_auth_rbac_audit.py`
- `backend/scripts/create_admin.py`
- `backend/tests/{test_security, test_ratelimit, test_google_oauth, test_auth_flows, test_mfa_rbac}.py`

### Files modified
- `backend/app/core/{config,errors}.py` (auth settings, AppError handler)
- `backend/app/db/models/{user,__init__}.py` (MFA columns, model registry)
- `backend/app/api/router.py` (auth router mounted)
- `backend/requirements{,-dev}.txt` (cryptography 51.0.1, pyotp 2.12.4, pgserver 0.1.4)
- `.env.example`, `TESTING_GUIDE.md`, `README.md`, `PROJECT_DECISIONS.md`, `PHASE_PROGRESS.md`

### Database changes
- Migration `0002`: `refresh_tokens`, `user_identities`, `auth_tokens`,
  `roles`, `permissions`, `role_permissions`, `user_roles`, `audit_logs`,
  `users.mfa_enabled/mfa_secret_ciphertext/mfa_secret_nonce`,
  + idempotent seed of 7 roles / 13 permissions / least-privilege mappings.

### API changes
19 auth endpoints under `/api/v1/auth/`:
register, verify-email, resend-verification, login, refresh, logout,
logout-all, password/forgot, password/reset, google, admin/login,
admin/mfa/{challenge,setup,enable,disable}, me, sessions (GET/DELETE).

### Tests performed (executed 2026-12-08)
1. `ruff check .` → **All checks passed**
2. `pytest` → **45 passed, 0 failed** — including:
   - end-to-end auth flows on **real PostgreSQL** (embedded, migrations
     0001+0002 applied): register→verify→login→me, refresh rotation,
     **reuse detection revoking whole family**, logout-all, password reset
     revoking sessions, session list/revoke
   - MFA full cycle: setup → enable (real TOTP) → challenge login →
     wrong-code rejection
   - RBAC enforcement against **seeded production mappings** (platform_admin
     denied `secrets.manage`, super_admin allowed, student denied)
   - Google verification: real RS256 with generated keys — valid/wrong
     aud/wrong iss/expired/unknown kid/garbage/not-configured cases
   - rate limiter: limit, 429 + Retry-After, per-IP scoping
   - security primitives: Argon2id, JWT type/expiry/tamper, AES-GCM
     tamper detection, UUIDv7 time-ordering
   - error envelope non-leakage (500 test proves no traceback/secret leak)
3. `alembic history` → `0001 -> 0002 (head)`; offline SQL for 0002 valid

**Not executed here:** SMTP transport against a real mail server; Google
JWKS endpoint over the network (blocked) — both code paths are real and
covered as documented in D-022; live Redis rate-limit path (memory
fallback tested instead).

### Security considerations
- No plaintext passwords/tokens anywhere; reuse detection tested;
  enumeration guards on register/forgot/resend; timing-equalized login;
  MFA secrets encrypted with env-derived key; audit survives rollbacks;
  rate limits on all sensitive endpoints; admin creation via interactive
  password script only.

### Known issues
- `REQUIRE_ADMIN_MFA=false` initially (admins enroll in Phase 5, then flip).
- Rate limiter fails open if Redis is down (documented; Nginx edge +
  readyz gating cover production posture).
- Embedded PG is 16.2 vs production 18 — schema uses only common features
  (documented in D-022).
- Google JWKS network fetch untested live from sandbox (blocked host).

### Pending work
- Phase 4 approval (D-023) → Phase 5.

### User approvals
| # | Decision | Approval |
|---|---|---|
| D-020 | Apple Sign-In deferred to iOS phase | ✅ Approved |
| D-021 | Auth policy details (verification gating, admin flow, MFA, rotation) | ✅ Recorded with phase |
| D-022 | Embedded-PG test infrastructure | ✅ Recorded with phase |
| D-023 | Phase 4 completion → proceed to Phase 5 | ⏳ Awaiting approval |

---

## Next proposed phase

### Phase 5 — Admin SaaS Foundation
Build: admin login (cookie sessions), dashboard shell, navigation, roles
& permissions management UI, user management, settings, audit-log viewer,
Secrets Vault foundation, feature flags — server-rendered Jinja2 + HTMX +
Tailwind with the admin design system.

---

## Phase 5 — Admin SaaS Foundation ✅ COMPLETED

### Objective
First working admin interface: secure cookie login (with MFA step),
dashboard, user management, roles matrix, audit viewer, settings, secrets
vault, feature flags — server-rendered, permission-gated, audited.

### Completed tasks
- [x] Admin hosting decided — same-domain `/admin/` (D-024); session
      design recorded (D-025)
- [x] Migration `0003`: `feature_flags`, `integration_secrets`,
      `system_settings`
- [x] Admin session: HttpOnly cookie (Path=/admin, SameSite=Lax, Secure in
      prod) = signed JWT bound to revocable session family — logout and
      user-suspension revoke instantly
- [x] Login form flow: credentials → dashboard; MFA second step when
      enabled; student accounts rejected; wrong-creds rate limited (5/min)
- [x] CSRF: Origin check on all admin POSTs (tested with foreign origin)
- [x] Dashboard: user/flag/secret stat cards, recent registrations,
      recent audit events
- [x] Users: search + status filter + pagination, detail page (roles,
      permissions, active sessions, activity), suspend (revokes sessions)
      and reactivate — both audited
- [x] Roles matrix: permission checkboxes per role, full-set replace,
      audited; least-privilege seed preserved (secrets.manage =
      super-admin only — test enforces)
- [x] Audit log viewer: filter by action, paginated
- [x] Settings: JSON key/value CRUD with validation, audited
- [x] Secrets vault: write-only form → AES-256-GCM at rest; page shows
      key/status/algorithm/rotated — **never the value** (tested);
      audit records key only
- [x] Feature flags: create + toggle, audited, server-side evaluation
      (foundation for Phase 16+ clients)
- [x] Design system: base template (sidebar nav, cards, tables, badges,
      forms), 10 Jinja2 templates, pinned CDN assets (D-025)
- [x] `scripts/create_admin.py` documented in README/ENVIRONMENT_SETUP
- [x] Docs: decisions (D-024…D-026), progress, README status

### Files created
- `backend/alembic/versions/0003_admin_foundation.py`
- `backend/app/db/models/admin.py`
- `backend/app/modules/admin/{__init__,sessions,deps,router}.py`
- `backend/app/templates/admin/` — 10 templates (base, login, dashboard,
  users_list, user_detail, roles, audit, settings, secrets, flags)
- `backend/tests/test_admin.py` (14 tests)

### Files modified
- `backend/app/main.py` (admin router mounted), `backend/app/db/models/__init__.py`
- `PROJECT_DECISIONS.md`, `PHASE_PROGRESS.md`, `README.md`

### Database changes
- Migration `0003`: feature_flags, integration_secrets (ciphertext+nonce,
  AES-256-GCM columns), system_settings.

### API changes
- No JSON API changes. 17 server-rendered routes under `/admin/`
  (login/logout, dashboard, users×4, roles×2, audit, settings×2,
  secrets×2, flags×3).

### Tests performed (executed 2026-12-08)
1. `ruff check .` → **All checks passed**
2. `pytest` → **59 passed, 0 failed** (45 from Phases 3–4 + 14 new):
   - login page, redirect-without-cookie, success + dashboard render
   - wrong password (401 page), student blocked (403), logout revocation
   - users search → suspend (API login blocked, sessions revoked) →
     reactivate, with audit assertions
   - secrets vault: encrypted at rest, decrypt roundtrip, **value never in
     HTML or audit rows**, rotation audited
   - flags create/toggle; settings JSON validation (400 on bad JSON)
   - roles matrix: platform_admin denied users.view after removal, seed
     policy restored (secrets.manage never granted)
   - audit page lists actions; CSRF foreign-Origin → 403
   - MFA UI login: code step → wrong code 401 → correct code session
3. Full-suite cross-test ordering verified (seed integrity across files)

**Not executed:** visual browser rendering of CDN assets (no browser in
sandbox); production `Secure` cookie flag path (needs `ENVIRONMENT=production`).

### Security considerations
- Cookie HttpOnly + SameSite=Lax + Path-scoped; session family revocation
  tested; CSRF Origin check tested; vault write-only end-to-end tested;
  all admin writes audited; permission gates tested for users/roles/audit/
  settings/secrets/flags; login rate limited.

### Known issues
- CDN assets need internet on the admin machine (self-host Phase 19).
- 403 errors render as JSON envelope (HTML error pages are a later
  polish item).
- `require_admin_mfa` still false — flip after admins enroll (D-021).

### Pending work
- Phase 5 approval (D-026) → Phase 6.

### User approvals
| # | Decision | Approval |
|---|---|---|
| D-024 | Admin on same domain `/admin` | ✅ Approved |
| D-025 | Admin session/CSRF/CDN/vault design | ✅ Recorded with phase |
| D-026 | Phase 5 completion → proceed to Phase 6 | ✅ Approved |

---

## Phase 6 — Mathematics Content Engine ✅ COMPLETED

### Objective
Flexible content tree (category → subcategory → topic → subtopic with
strict hierarchy rules), question bank per type (mcq, numeric,
true_false, missing_number, calc_challenge) with duplicate/search/edit,
explanations/hints/difficulty, CSV + Excel bulk import through ONE
shared validation engine (D-027), publishing with content
versioning/snapshots, published-only JSON APIs for the app — every
write gated by `content.manage` and audited.

### Completed tasks
- [x] Import format decided — CSV + Excel both, shared engine,
      openpyxl 3.1.5 (D-027)
- [x] Migration `0004`: `content_nodes` (parent+slug unique with
      NULLS NOT DISTINCT, type/status/difficulty CHECKs),
      `questions` (answer/options JSONB, source, content_version),
      `question_versions` + `content_node_versions` (snapshot rows,
      FK CASCADE)
- [x] Content service: hierarchy enforcement (root=category, strict
      chain, subtopic=leaf, sibling slug uniqueness), publish snapshots,
      published-edit version bump + snapshot, delete refused while
      children/questions exist
- [x] Question lifecycle: per-type validation, draft/publish/unpublish,
      duplicate → fresh draft, published-edit bumps content_version
- [x] Bulk import (CSV/XLSX): shared `validators.py`, all-or-nothing,
      row-numbered errors (`row N: …`), node_path resolution
      (slash-separated slugs), duplicate-statement detection,
      `source="import"` drafts
- [x] Admin pages: `/admin/content` tree, node create/detail/edit +
      publish/unpublish/delete; `/admin/questions` list with
      search/status/type filters; question form (per-type fields);
      import page — all `content.manage` + CSRF gated
- [x] App API: `GET /api/v1/math/tree`, `/nodes/{id}`,
      `/nodes/{id}/questions` — Bearer auth, **published-only**
- [x] Tests: hierarchy rules, validator matrix, publish/version
      bumps, duplicate, CSV valid/invalid, Excel valid/invalid,
      API published-only + 404s, permission gates (403/303), audit
      actions

### Files created
- `backend/alembic/versions/0004_content_engine.py`
- `backend/app/db/models/content.py`
- `backend/app/modules/content/` — `validators.py`, `repositories.py`,
  `service.py`, `admin_router.py`, `api_router.py`, `__init__.py`
- `backend/app/templates/admin/` — `content_list.html`,
  `node_form.html`, `node_detail.html`, `questions_list.html`,
  `question_form.html`, `question_import.html`
- `backend/tests/test_content.py`

### Files modified
- `backend/app/db/models/__init__.py` (exports)
- `backend/app/main.py` (mount content routers)
- `backend/requirements.txt` (+ openpyxl==3.1.5)

### Database changes
- Alembic `0003 → 0004` (applied in tests via `alembic upgrade head`).

### API changes
- `GET /api/v1/math/tree` · `GET /api/v1/math/nodes/{id}` ·
  `GET /api/v1/math/nodes/{id}/questions` — auth required,
  published content only; answers included (offline verification
  per OFFLINE_SYNC_DESIGN).

### Tests performed (executed 2026-12-08)
- `pytest`: **71 passed, 0 failed** (12 new content tests).
- `ruff check`: clean.

### Security considerations
- All admin content writes: `content.manage` permission + CSRF Origin
  check + audit rows (`content.node_created/updated/published/deleted`,
  `content.question_*`, `content.import_completed`).
- App API: Bearer auth only; drafts and unpublished nodes never leak
  (tested 404/omission).

### Known issues
- Import preview/dry-run mode and download template are later polish.
- API `content_version` manifests for offline sync packaging arrive
  with Phase 9.

### Pending work
- None — Phase 6 approved (D-028); Phase 7 ready to start.

### User approvals
| # | Decision | Approval |
|---|---|---|
| D-027 | Import = CSV + Excel, one shared engine | ✅ Approved (ask_user) |
| D-028 | Phase 6 completion → proceed to Phase 7 | ✅ Approved |

---

## Phase 7 — Progress & Level Unlock Engine ✅ COMPLETED

### Objective
Server-authoritative progress engine: practice sessions, immutable
per-question attempts, level completion derived from thresholds, and
level unlocks derived from rules (never stored) — with unlock-bypass
tests as the phase gate (TESTING_GUIDE). Decisions D-029 (scope) and
D-030 (session flow + admin levels CRUD).

### Completed tasks
- [x] Migration `0005`: `levels` (unlock_rule JSONB, thresholds,
      CHECKs), `level_prerequisites` (self-ref CHECK), `practice_sessions`
      (mode/status/source CHECKs), `attempts` (UNIQUE(user_id, event_id)
      duplicate-sync guard, validation_status), `user_level_progress`
      (PK user+level, confirmed flag for future offline provisional rows)
- [x] Shared answer engine `progress/validators.check_answer` — mcq/
      missing_number (letter or exact option text), numeric/calc (value ±
      tolerance), true_false — used by ingest; client never sends
      correctness
- [x] Session flow: POST /sessions (level|free; sprint/daily deferred) →
      per-question answer (server-validated, immutable attempt, session
      counters) → complete (all-answered gate, min_accuracy_pct +
      min_passing_score + required_attempts → progress, best metrics) →
      abandon frees the one-active-session slot
- [x] Unlock derivation on read: no rule = always; prerequisites mode
      (level_prerequisites table authoritative, D-030); score mode
      (best_score ≥ min_score); cycles rejected at service layer
      (topological check, flushed edges — autoflush=False pitfall)
- [x] Bypass protections tested: locked level start → 403, forged
      is_correct/status/score fields ignored, early complete → 400,
      failing thresholds never completes, no direct progress endpoint
      (404/405), cross-user session → 404, unpublished/out-of-scope
      questions → 404/403, idempotent event_id replay → no double count
- [x] Admin `/admin/levels` CRUD (thresholds, unlock mode UI with
      prereq checkboxes / score source, publish/unpublish/delete) —
      content.manage + CSRF + audited (content.level_*); delete refused
      when progress exists or other levels depend on it
- [x] Sidebar nav unified: Content / Questions / Levels on all admin pages

### Files created
- `backend/alembic/versions/0005_progress_levels.py`
- `backend/app/db/models/progress.py`
- `backend/app/modules/progress/` — `validators.py`, `repositories.py`,
  `service.py`, `admin_router.py`, `api_router.py`, `__init__.py`
- `backend/app/templates/admin/` — `levels_list.html`, `level_form.html`
- `backend/tests/test_progress.py`

### Files modified
- `backend/app/db/models/__init__.py` (exports)
- `backend/app/main.py` (mount progress routers)
- `backend/app/modules/admin/router.py` + `content/admin_router.py` (NAV)

### Database changes
- Alembic `0004 → 0005` (applied in tests via `alembic upgrade head`).
- Note: `levels.badge_id` deferred — `badges` table is Phase 8.

### API changes
- `GET /api/v1/progress/levels` — published levels + derived
  unlocked/completed/best metrics
- `POST /api/v1/progress/sessions` · `GET /sessions/{id}` ·
  `POST /sessions/{id}/answer` · `POST /sessions/{id}/complete` ·
  `POST /sessions/{id}/abandon` — Bearer auth

### Tests performed (executed 2026-12-08)
- `pytest`: **82 passed, 0 failed** (11 new progress tests incl. the
  unlock-bypass gate).
- `ruff check`: clean.

### Security considerations
- Correctness, completion and unlock state are all server-derived;
  attempts immutable + idempotent; cross-user session access denied;
  level admin writes permission-gated + CSRF + audited.
- XP/coin values are stored on level config but NOT dispensed yet
  (Phase 8 ledgers) — no fake economy.

### Known issues
- `sprint` / `daily_challenge` modes return 400 until their phase.
- Offline attempt ingest (provisional → confirmed) is Phase 9.
- Level config edits bump `content_version` but snapshot tables for
  levels are not in the approved schema (no level_versions table).

### Pending work
- Phase 7 approval → Phase 8.

### User approvals
| # | Decision | Approval |
|---|---|---|
| D-029 | Phase 7 scope: progress + unlock engine | ✅ Approved (ask_user) |
| D-030 | Session flow + admin levels CRUD | ✅ Approved-by-default |

---

## Phase 8 — Core Rewards (Gamification) ✅ COMPLETED

### Objective
Append-only XP/coin ledgers with idempotent awards (the duplicate-reward
gate), Phase 7 level rewards actually credited, server-date streaks,
and server-evaluated badge/achievement conditions (D-032 scope, D-033
defaults). Missions/challenges/leaderboards deferred (scheduling).

### Completed tasks
- [x] Migration `0006`: `xp_ledger` / `coin_ledger` (partial
      UNIQUE(event_id), reason/source CHECKs, xp delta > 0, coins
      negative only for purchase/correction), `badges`/`achievements`
      (key UNIQUE, condition JSONB, status), `user_badges`/
      `user_achievements` (idempotent grants), `user_streaks`
- [x] Award engine: `award_xp`/`award_coins` (append-only, running
      balance_after, duplicate event_id → no-op), `award_level_rewards`
      with **deterministic event_ids per session** — replays cannot
      double-pay
- [x] Level rewards wired into `complete_session` — same transaction as
      completion (atomic); complete response returns `rewards` +
      `new_badges`
- [x] Streaks: daily/longest/weekly updated on every completed session
      using server UTC date only (same-day = no double count, gap =
      reset, consecutive ISO weeks for weekly)
- [x] Condition engine: `streak_days`, `xp_total`, `levels_completed`;
      unknown types never award; empty condition = definition only;
      grants idempotent (savepoint + IntegrityError skip)
- [x] Admin `/admin/badges` + `/admin/achievements` CRUD (JSON condition
      with quick-fill, draft/published) — content.manage + CSRF +
      audited (gamification.*); delete refused once users own a reward
- [x] App API `GET /api/v1/me/rewards` — balances, streak, granted list
- [x] Tests: duplicate-reward gate (replay + event_id), ledger
      integrity (sum == balance_after), streak transitions, condition
      matrix incl. unknown type, admin validation/gates/audit

### Files created
- `backend/alembic/versions/0006_gamification.py`
- `backend/app/db/models/gamification.py`
- `backend/app/modules/gamification/` — `validators.py`,
  `repositories.py`, `service.py`, `admin_router.py`, `api_router.py`,
  `__init__.py`
- `backend/app/templates/admin/` — `rewards_list.html`,
  `reward_form.html`
- `backend/tests/test_gamification.py`

### Files modified
- `backend/app/db/models/__init__.py` (exports)
- `backend/app/main.py` (mount reward routers)
- `backend/app/modules/progress/service.py` (award wiring)
- `backend/app/modules/progress/api_router.py` (complete response)
- admin/content/progress `admin_router.py` NAVs (Rewards link)

### Database changes
- Alembic `0005 → 0006` (applied in tests via `alembic upgrade head`).
- Missions/challenges/leaderboards (§5.5–5.7) NOT created — later phase.

### API changes
- `GET /api/v1/me/rewards` — Bearer auth; balances/streak/badges.
- `POST /api/v1/progress/sessions/{id}/complete` response extended with
  `rewards` {xp_awarded, coin_awarded, duplicate} + `new_badges`.

### Tests performed (executed 2026-12-08)
- `pytest`: **88 passed, 0 failed** (6 new gamification tests).
- `ruff check`: clean.

### Security considerations
- No client-controlled credit path: awards originate only from server
  events (level completion); event_id UNIQUE blocks replays end-to-end;
  admin definitions permission-gated + CSRF + audited; XP cannot go
  negative (CHECK + service guard).

### Known issues
- Missions, challenges, leaderboards pending (Celery scheduling).
- Coin spends have no UI yet (shop phase) — schema CHECK ready.
- Weekly streak = consecutive ISO weeks with any activity (documented
  semantics).

### Pending work
- Phase 8 approval → Phase 9.

### User approvals
| # | Decision | Approval |
|---|---|---|
| D-032 | Phase 8 scope: core rewards subset | ✅ Approved (ask_user) |
| D-033 | Streak trigger, admin CRUD, API defaults | ✅ Approved-by-default |

---

## Phase 9 — Offline Sync Foundation ✅ COMPLETED

### Objective
Server contracts from OFFLINE_SYNC_DESIGN §4 (D-036): idempotent batch
ingest, ATTEMPT replayed through the existing progress + gamification
engines (offline attempts become server truth), status watermarks,
full-state changes snapshot (D-037 defaults).

### Completed tasks
- [x] Migration `0007` per DATABASE_SCHEMA §9.1/§9.2: `sync_events`
      (UNIQUE(user_id, event_id), type/status CHECKs, JSONB payload +
      result, quarantine statuses) + `sync_state` (per-user/device
      last_seq, server_watermark)
- [x] `POST /api/v1/sync/events` — batch 1–100, per-event results;
      duplicate event_id returns stored result (never reprocessed)
- [x] ATTEMPT handler: client-generated session id → `start_session`
      (source=offline), `answer_question` (source=offline, server
      computes correctness), `complete=true` → SAME completion/streak/
      reward engines; completion criteria re-checked server-side
      (attempt kept + `completion_error` when unmet)
- [x] PREFERENCE allowlist (timezone IANA / language pattern / settings
      shallow merge); PROGRESS stored-as-history (numbers never
      trusted); ANALYTIC stored
- [x] `GET /api/v1/sync/status` (counts + per-device monotonic last_seq
      + watermark) and `GET /api/v1/sync/changes` (full state: levels
      with unlock flags, unlocked ids, rewards, content versions)
- [x] Tests: offline session + rewards + duplicate-reward gate,
      server-authoritative completion, per-event rejections with
      quarantine records, preferences, status/changes, auth/limits

### Files created
- `backend/alembic/versions/0007_sync.py`
- `backend/app/db/models/sync.py`
- `backend/app/modules/sync/` — `schemas.py`, `service.py`,
  `api_router.py`, `__init__.py`
- `backend/tests/test_sync.py`

### Files modified
- `backend/app/db/models/__init__.py` (exports)
- `backend/app/main.py` (mount sync router)
- `backend/app/modules/progress/service.py` — `start_session` gains
  `session_id` + `source` kwargs (HTTP callers unchanged, defaults
  keep old behaviour); `answer_question` gains `source` (attempts via
  sync are tagged `offline`; DB CHECK already allowed it)

### Database changes
- Alembic `0006 → 0007` (applied in tests via `alembic upgrade head`).
- Implements §9.1/§9.2 exactly — no schema drift.

### API changes
- `POST /api/v1/sync/events`, `GET /api/v1/sync/status`,
  `GET /api/v1/sync/changes` (all Bearer auth, no extra scopes).
- No existing endpoint changed.

### Tests performed (executed 2026-12-08)
- `pytest`: **96 passed, 0 failed** (8 new sync tests).
- `ruff check`: clean.

### Security considerations
- Server recomputes correctness/completion/rewards — client numbers
  never applied (offline dimension of the bypass protection).
- Idempotency (user_id, event_id) → replay cannot mint attempts or
  rewards; cross-user session ids leak nothing (404).
- Batch caps (100) + payload field limits + rate limiting apply.

### Known issues
- seq ordering enforced by client batching only (MVP, D-037);
  device_id stored for future enforcement.
- `changes` returns full state (fine at current scale; delta
  pagination later).
- Download-ticket / object storage, Flutter sync engine = later phases.

### Pending work
- Phase 9 approval → Phase 10.

### User approvals
| # | Decision | Approval |
|---|---|---|
| D-036 | Phase 9 scope: contracts + ATTEMPT ingest | ✅ Approved-by-default (ask_user) |
| D-037 | Full-state changes, seq policy, PREFERENCE allowlist | ✅ Approved-by-default |

---

## Phase 10 — Flutter Foundation ✅ COMPLETED (scaffold authored)

### Objective
D-017 monorepo `app/` + D-038 full foundation scaffold per
SYSTEM_ARCHITECTURE §4.1, with D-040 GitHub-verified package
constraints. Execution boundary: no Flutter SDK / pub.dev in the
authoring environment — `pub get`, codegen, analyze and tests run on
the user's machine (approved §2.4 pinning policy).

### Completed tasks
- [x] `app/pubspec.yaml` — every direct dependency verified against
      GitHub releases/tags (D-040 table): bloc 9.2.3 / flutter_bloc
      9.1.3 / hydrated_bloc 11.0.2, dio 5.11.1, drift 2.35.4 (exact,
      D-010) + drift_dev 2.35.3 + drift_flutter 0.3.1 +
      sqlite3_flutter_libs 0.5.42, go_router 2.5.2,
      flutter_secure_storage 11.2.0, json_annotation 4.12.0,
      json_serializable 6.15.2, build_runner 2.17.1
- [x] `analysis_options.yaml` — explicit ruleset (flutter_lints
      unverifiable, D-040)
- [x] Structure per §4.1: main.dart bootstrap, app/{router,theme,di},
      core/{network,database,storage,errors,constants,sync}, features
      (auth/home have pages; rest are documented .gitkeep placeholders),
      shared/, test/
- [x] Material 3 theme + `AppTokens` ThemeExtension (§4.2 spacing/
      radius/semantic colors)
- [x] `AppScope` InheritedWidget DI (constructor injection — no
      get_it/provider, D-039)
- [x] `ApiClient` (Dio, `--dart-define=API_BASE_URL`) + bearer/401
      `AuthInterceptor` (refresh flow deferred with auth feature)
- [x] `TokenStorage` (flutter_secure_storage only — never SQLite)
- [x] `AppDatabase` (Drift, schemaVersion 1, ordered-migration
      template) + `SyncQueue` table mirroring the Phase 9 server
      contract (event_id idempotency key, seq, status, attempts)
- [x] `ApiPaths` constants for all live backend contracts
- [x] Home + login placeholder pages, smoke test (2 widget tests)
- [x] `app/README.md` — exact local sequence: flutter create →
      pub get → build_runner → analyze → test → run, plus conflict
      troubleshooting (lock file = the pinning policy artifact)

### Files created
- `app/pubspec.yaml`, `app/analysis_options.yaml`, `app/.gitignore`,
  `app/README.md`
- `app/lib/main.dart` + `app/lib/{app,core,features,shared}/…` (15 Dart
  files total incl. test)
- `app/test/smoke_test.dart`

### Files modified
- `README.md` (status), `TESTING_GUIDE.md` (Flutter section)

### Database changes
- None (Flutter side only; Drift schemaVersion 1 created at first run).

### API changes
- None — constants reference Phase 4/7/8/9 contracts as-is.

### Tests performed (executed 2026-12-08)
- Python-side sanity ONLY: all package imports resolve to real files,
  bracket balance, drift annotations present — PASSED (15 files).
- Backend `ruff check`: clean (unchanged).
- **`flutter pub get` / `flutter analyze` / `flutter test`: NOT
  EXECUTED — no Flutter SDK and no pub.dev access in this environment.**
  They are the first steps in `app/README.md` on the user's machine.

### Security considerations
- Tokens exclusively in platform keystore/keychain (§2); API base URL
  only via dart-define; 401 → shell callback (no token logging anywhere).

### Known issues
- No platform/ folders yet — generated by `flutter create .` (README
  step) since the SDK was unavailable here.
- `app_database.g.dart` not present until local build_runner (D-039).
- go_router constraint ^2.5.2 is the highest tag visible in this
  environment's GitHub view (D-040) — if pub resolution against
  Flutter 3.50.2 rejects it, raise the constraint and commit the lock.
- freezed / connectivity_plus deferred with reasons (D-040).

### Pending work
- Phase 10 approval → user runs the app/ README sequence locally and
  reports results → Phase 11.

### User approvals
| # | Decision | Approval |
|---|---|---|
| D-038 | Phase 10 scope: full foundation scaffold | ✅ Selected ("full_scaffold") |
| D-039 | No codegen committed, InheritedWidget DI, dart-define URL | ✅ Approved-by-default |
| D-040 | Verified Dart package constraints (GitHub tags) | ✅ Approved-by-default |

---

## Phase 11 — Flutter Auth Feature ✅ COMPLETED (scaffold-authored)

### Objective
D-042: real Login/Register against Phase 4 contracts, AuthCubit
(approved bloc stack), token persistence, auth-aware route guard, and
the D-039-pending refresh-token flow — first real feature on the
Phase 10 foundation.

### Completed tasks
- [x] `features/auth/`: domain (`AuthUser`/`AuthSession`,
      `AuthRepository` interface), data (`AuthRepositoryImpl` — envelope
      error mapping → `AppException`, offline-safe `restoreSession`),
      presentation (`AuthCubit`/`AuthState`, login, register, splash)
- [x] Contracts wired exactly as backend: POST /auth/login → tokens +
      user; POST /auth/register → message (no auto-login, D-043);
      GET /auth/me session bootstrap; POST /auth/logout (public,
      refresh-token body) + local clear
- [x] **Refresh flow (D-039 delivered):** `AuthInterceptor` — 401 →
      single-flight POST /auth/refresh → save pair → retry original
      once; failure → clear + onUnauthorized; bare Dio for refresh so
      it cannot recurse
- [x] Auth-aware router: `buildRouter(auth)` + pure `authRedirect`
      (unknown → /splash, unauth → /login, auth leaves auth screens),
      `refreshListenable` on cubit stream; AppScope carries the cubit;
      main.dart bootstraps session after first frame
- [x] Tests authored (NOT executed here — no Flutter SDK, D-038
      boundary): auth_cubit_test (7), router_redirect_test (3),
      auth_flow_test (5 widget tests incl. snackbar-timer drain)
      — 15 checks total, fake repository, zero new packages

### Files created
- `app/lib/features/auth/**` (domain/data/presentation: 7 files)
- `app/lib/features/auth/presentation/{login,register,splash}_page.dart`
- `app/test/{auth_cubit_test,router_redirect_test,auth_flow_test}.dart`,
  `app/test/helpers/fakes.dart`

### Files modified
- `app/lib/app/router/app_router.dart` (buildRouter + guard),
  `app/lib/app/di/app_scope.dart` (+auth), `app/lib/main.dart`
  (wiring), `app/lib/core/network/auth_interceptor.dart` (refresh),
  `app/lib/core/network/api_client.dart` (baseUrl passthrough),
  `app/lib/core/constants/api_paths.dart` (+me)
- `app/test/smoke_test.dart` (removed — superseded by auth_flow_test)
- `app/README.md`, `TESTING_GUIDE.md`

### Database changes
- None.

### API changes
- None (consumes Phase 4 endpoints only).

### Tests performed (executed 2026-12-08)
- Python-side sanity: import resolution + bracket balance + no
  stale-symbol references — PASSED (25 Dart files).
- Backend `ruff check` + full pytest unchanged (not touched).
- **`flutter analyze` / `flutter test`: NOT EXECUTED (no SDK in this
  environment)** — run via `app/README.md` locally; 15 checks authored.

### Security considerations
- Tokens only in keystore; refresh is single-flight (no stampede);
  retry-once flag prevents infinite 401 loops; logout always clears
  locally even if the server call fails.

### Known issues
- go_router `state.location` API assumes the pinned ^2.5.2 surface —
  verify at first local `flutter analyze`.
- Forgot/reset password remains web-only (D-043); MFA screens out of
  student app (D-043).

### Pending work
- Phase 11 approval → local `pub get` + `analyze` + `test` on the
  user's machine → Phase 12.

### User approvals
| # | Decision | Approval |
|---|---|---|
| D-042 | Phase 11 scope: Flutter auth feature | ✅ Selected ("auth") |
| D-043 | No MFA/forgot-password in app; register → message flow | ✅ Approved-by-default |

---

## Phase 12 — Core Loop (Flutter, online) ✅ COMPLETED (scaffold-authored)

### Objective
D-045: the actual math loop on the app — browse published content
(Phase 6 API), run a free practice session (Phase 7 API), see the
server's verdict per question, finish → rewards screen (XP/coins/
balances/badges). Offline (cache + sync engine) is the next phase.

### Completed tasks
- [x] `features/categories/`: `ContentNodeModel`/`QuestionModel`
      (tolerant fromJson), `ContentRepository(Impl)` against
      GET /math/tree · /math/nodes/{id} · …/questions, tree cubit +
      node cubit, browse page (expandable cards) + node detail page
      (description, children, Start practice)
- [x] `features/practice/`: `PracticeSessionModel`/`AnswerVerdict`/
      `SessionOutcome`, `PracticeRepository(Impl)` (start free, submit
      with client v4 UUID event_id — local helper, D-046, complete,
      abandon), `PracticeCubit` state machine:
      loading → answering → feedback → readyToComplete → result |
      failure — with 409 active-slot recovery (abandon stale session,
      single retry), empty-question + nested-subtree guards (abandon +
      honest failure instead of a completion deadlock)
- [x] `PracticePage`: progress bar, per-type inputs (mcq/missing →
      option tiles, true_false → buttons, numeric → number field),
      server verdict + explanation, finish summary, result screen
      (accuracy, correct count, +XP/+coins chips, balances, new
      badges), leave-confirmation → abandon
- [x] Router: `/categories`, `/node/:nodeId`, `/practice/:nodeId`
      (go_router v2 `state.params`); home now offers Browse content
- [x] Shared: `mapApiError` (envelope → AppException with details),
      `newUuidV4()` local helper, AppException +details
- [x] Tests authored (NOT executed here — D-038 boundary): models (3),
      content cubits (5), practice cubit (7), widget flows (3 — full
      MCQ run to result, numeric submission, empty-question failure)
      = **18 checks**, all with in-memory fakes, zero new packages

### Files created
- `app/lib/features/categories/**` (7 files), `app/lib/features/practice/**`
  (6 files), `app/lib/core/utils/uuid.dart`,
  `app/lib/core/network/api_error.dart`
- `app/test/{content_models,content_browsing,practice_cubit,practice_flow}_test.dart`

### Files modified
- `app/lib/app/router/app_router.dart` (+3 routes),
  `app/lib/features/home/presentation/home_page.dart` (browse entry),
  `app/lib/core/constants/api_paths.dart` (+content/session paths),
  `app/lib/core/errors/app_exception.dart` (+details),
  `app/test/helpers/fakes.dart` (+content/practice fakes),
  `app/README.md`

### Database changes
- None (consumes Phase 6/7 APIs as-is).

### API changes
- None — read/execute only against existing contracts.

### Tests performed (executed 2026-12-08)
- Python-side sanity: 44 Dart files — import resolution, bracket
  balance, no stale references (appRouter/scope.content/RadioListTile),
  imports-before-declarations — PASSED.
- Backend ruff untouched-clean.
- **`flutter analyze` / `flutter test`: NOT EXECUTED (no SDK here)** —
  18 checks run locally via `app/README.md`.

### Security considerations
- Answer judging stays server-side (client sends raw answer only);
  event_id per attempt (idempotency); sessions are per-user scoped by
  the backend; no answer payloads stored locally in this phase.

### Known issues
- Free sessions span the subtree but the questions endpoint is
  per-node — nested topics are refused with a clear message (guard +
  abandon) until a subtree questions endpoint or cache lands with the
  offline phase.
- go_router v2 `state.params` API assumed (verify at first analyze).
- Time spent per answer sent as 0 (timer UI arrives with polish).

### Pending work
- Phase 12 approval → Phase 13 (offline: Drift content cache +
  sync engine + provisional UI, per D-045 sequencing) — DONE, see Phase 13 below.

### User approvals
| # | Decision | Approval |
|---|---|---|
| D-045 | Phase 12 scope: core loop online | ✅ Selected ("core_loop") |
| D-046 | Local UUID helper, server-side judging, test strategy | ✅ Approved-by-default |

## Phase 13 — Offline Client ✅ COMPLETED (scaffold-authored)

### Objective
D-047: the offline half of OFFLINE_SYNC_DESIGN §5/§9 — Drift content
cache (cache-aside browsing + practice once downloaded), SyncEngine
(drain → POST /sync/events, backoff, single-flight, watermark),
offline practice with local verdicts + queued ATTEMPT events +
provisional "will sync" UI, and the Home sync-status surface with a
manual Sync now.

### Completed tasks
- [x] Drift schema v2 (migration guarded `from < 2`): `CachedNodes`,
      `CachedQuestions` (TTL cache), `LocalSessions` (offline session
      records), `AppPrefs` (device_id/next_seq/last_watermark/
      last_sync_at), `sync_queue.lastError` (quarantine reason)
- [x] `ContentRepositoryImpl` cache-aside: network → cache write;
      network error → cache fallback; cache miss → typed `offline`
      error (honest "not downloaded" on browse/practice)
- [x] `SyncTransport` seam + `ApiSyncTransport` (Dio: POST
      /sync/events, GET /sync/changes; DioException → AppException) —
      unit-testable without network, no connectivity package (D-040)
- [x] `SyncEngine` (ChangeNotifier): monotonic seq, auto-drain on
      enqueue, single-flight, 50-event batches, exp backoff 1s→300s +
      jitter, `isOnline` = last-drain approximation (D-048),
      processed/duplicate → delete, rejected → quarantine + lastError,
      changes-apply MVP = watermark + last_sync_at, `syncNow()`
- [x] Offline practice: `startOffline` (cache-only), per-answer
      `queueAttempt` (ATTEMPT event, `answer_raw='$answer'`,
      complete-on-last), `finishOffline`/`abandonOffline`; cubit
      auto-falls-back on network errors, local verdicts via
      `answer_check.dart` (mirror of server validators incl. string
      parsing), provisional result (xp0/coin0/no badges) + persistent
      offline banner; local session marked synced when events drain
- [x] Sync status surface (§9): Home `_SyncStatusLine` (pending
      count / offline / last-synced + manual **Sync now**), hidden
      when AppScope engine absent (minimal test harnesses)
- [x] Wiring: AppScope +engine/+content/+practice (+`maybeOf`),
      main.dart (loadStatus + opportunistic first drain), pages read
      `scope.content`/`scope.practice`
- [x] Tests authored (NOT executed here — D-038 boundary):
      `answer_check` (8), `practice_offline` (6), `sync_engine` (6;
      FakeTransport + NativeDatabase.memory), offline-banner widget
      test; fakes extended (+4 offline methods, `failNetwork`).
      Python sanity: **53 Dart files ALL PASSED**

### Files created/changed
- `app/lib/core/database/tables/{content_cache,user_progress_local,app_prefs}.dart`,
  `core/sync/{sync_transport,sync_engine}.dart`,
  `core/utils/answer_check.dart`
- `app_database.dart` v2 migration; `content_repository_impl.dart`
  (cache-aside); `practice_repository_impl.dart` (offline ops);
  `practice_{cubit,state,repository}`; `main.dart`; `app_scope.dart`;
  home/categories/node/practice pages
- `app/test/{answer_check,practice_offline,sync_engine}_test.dart`,
  `practice_flow_test.dart` (+offline banner), `helpers/fakes.dart`
- NOT done → Phase 14 candidates: foreground-resume sync trigger,
  admin visibility for devices/queue, web DB factory switch,
  connectivity-aware resume UX

### User approvals
| # | Decision | Approval |
|---|---|---|
| D-047 | Phase 13 scope: offline client | ✅ Selected ("continue") |
| D-048 | MVP defaults (watermark-only apply, SyncTransport seam, no fake XP) | ✅ Approved-by-default |

## Phase 14 — Gamification UI ✅ COMPLETED + LOCALLY VERIFIED

### Objective
D-049: surface Phase 7/8 rewards in the student app — balances,
streak, badges, achievements + a learner leaderboard. Backend had no
student leaderboard endpoint → D-050 added a minimal one.

### Completed tasks
- [x] Backend: `GET /api/v1/leaderboard` (auth) — XP in last N days
      (default 7, clamp 1..30), top N (default 10, clamp 1..50),
      `{days, entries:[{rank, name, xp}]}`, **display names only**
      (D-050 privacy); `service.leaderboard()` group-by query;
      separate router (not under `/api/v1/me`)
- [x] Backend tests (`tests/test_leaderboard.py`, 4): ordering +
      window filter + privacy keys, auth 401, clamps, zero-XP user
      absent. **Full suite: 100 passed** (was 96), ruff clean
- [x] App `features/rewards/`: `RewardsSnapshot`/`StreakInfo`/
      `RewardItem`/`LeaderboardEntry` (tolerant fromJson),
      `RewardsRepository(Impl)` (GET /me/rewards + /leaderboard),
      `RewardsCubit` (leaderboard fails soft → D-050), `RewardsPage`
      (balance cards, streak card, top-learners list, badge chips,
      achievements list, pull-to-refresh, failure+retry, empty states)
- [x] Wiring: `/rewards` route, Home "My rewards" button, AppScope
      `+rewards`, main.dart construction; widget-test `cubit` param
      (D-046 injection pattern)
- [x] Tests authored (NOT executed here — D-038 boundary):
      rewards_models (3), rewards_cubit (4), rewards_flow widget (3);
      `FakeRewardsRepository` in fakes. Python sanity: **62 Dart
      files ALL PASSED**
- [x] **Local verification (user machine, D-055):**
      `flutter analyze` → No issues found;
      `flutter test` → **64/64 passed** after fixing the widget-test
      teardown hang (bloc `close()` awaited from `addTearDown` lives
      outside the fake-async zone). Rules adopted in D-055.

### Files created/changed
- `backend/app/modules/gamification/{service,api_router}.py`,
  `backend/app/main.py`, `backend/tests/test_leaderboard.py`
- `app/lib/features/rewards/**` (5 files), `app_router.dart`,
  `home_page.dart`, `app_scope.dart`, `main.dart`, `api_paths.dart`
- `app/test/{rewards_models,rewards_cubit,rewards_flow}_test.dart`,
  `helpers/fakes.dart`
- NOT done → future: richer leaderboard (weekly/monthly periods,
  own-rank callout), icon_url CDN for badges, offline caching of
  rewards snapshot

### User approvals
| # | Decision | Approval |
|---|---|---|
| D-049 | Phase 14 scope: gamification UI | ✅ Selected ("gamification_ui") + ✅ Phase formally APPROVED after local 64/64 |
| D-050 | MVP defaults (leaderboard endpoint shape, fails-soft leaderboard, display-name privacy) | ✅ Approved-by-default |
| D-055 | Phase 14 local verification results + widget-test teardown rules | ✅ Recorded (automated verification, no product change) |

## Phase 15 — Public Website (SEO-first) ✅ IMPLEMENTED

### Objective
D-056..D-058: an SEO-first marketing site + content hub rendered by the
same FastAPI app (SYSTEM_ARCHITECTURE §5) — crawlable HTML, canonical
URLs, Open Graph, JSON-LD, sitemap/robots, CMS-managed content, and an
admin editor so copy ships without a deploy.

### Completed tasks
- [x] **Data (migration `0008`)**: `pages` + `blog_posts` — platform
      owned, `status` draft|published (CHECK), unique slug indexes,
      `(status, published_at)` index for sitemap queries, cached
      `body_html`. Models in `app/db/models/site.py`, registered in the
      models package.
- [x] **Markdown** (`markdown==3.11.4`, PyPI-verified, no transitive
      deps): raw HTML neutralised (`<script>` → `&lt;script&gt;`),
      autolinks preserved, tables + sane_lists enabled, `plain_text()`
      for excerpts/meta.
- [x] **Public routes** (`app/modules/site/api_router.py`): `/`,
      `/features`, `/pricing`, `/about`, `/contact`, `/faq`, `/privacy`,
      `/terms`, `/blog`, `/blog/{slug}`, `/sitemap.xml`, `/robots.txt`.
- [x] **SEO** (`app/modules/site/seo.py` + `templates/site/base.html`):
      `settings.public_site_url` → absolute canonicals; description,
      canonical, OG, Twitter card on every page; JSON-LD — Organization
      + WebSite (home), BreadcrumbList (pages/posts index), Article
      (posts), FAQPage (FAQ). `</`-escaped to stay inside `<script>`.
- [x] **Sitemap/robots**: published rows only, `lastmod` from
      `updated_at`, correct `sitemaps.org` namespace; robots disallows
      `/admin`, `/api`, `/docs`, `/redoc` and links the sitemap.
- [x] **Draft isolation**: every public query filters published; a
      draft 404s on its own slug and is absent from index + sitemap.
- [x] **404 split**: site paths render an HTML 404 (`noindex`);
      `/api`, `/admin`, asset paths keep the JSON envelope.
- [x] **Admin CMS** (`/admin/pages`, `/admin/blog` + new/edit/delete and
      a re-run-seed action): `cms.manage` gate (seeded in 0002),
      CSRF origin check, audit before/after, 303 redirects,
      slug/title/body-length validation, system pages can be
      unpublished but never deleted.
- [x] **Seed**: `backend/content/site/{pages,blog}/*.md` front matter +
      idempotent `seed_all()` (also callable from the admin UI);
      8 pages + 3 articles ship with the phase.
- [x] **Tests**: `tests/test_site.py` — 38 cases (routes, SEO head,
      JSON-LD per page type, canonicals, sitemap/robots, drafts, 404
      split, markdown escaping/autolinks/plain_text, front-matter
      parsing, seed idempotency + coverage, admin CRUD/validation/
      delete guard/seed endpoint, `cms.manage` gate).
- [x] **Regression suite**: full backend **150 passed** (was 100),
      ruff clean. `tests/test_errors.py` updated for the new 404 split.

### Files created/changed
- `backend/alembic/versions/0008_site_cms.py`
- `backend/app/db/models/site.py`, `backend/app/db/models/__init__.py`
- `backend/app/modules/site/{api_router,admin_router,repositories,seo,markdown,seed}.py`
- `backend/app/templates/site/` (12 templates incl. `sitemap.xml`)
- `backend/app/templates/admin/{pages_list,page_form,blog_list,blog_form}.html`
- `backend/content/site/pages/*.md` (8), `backend/content/site/blog/*.md` (3)
- `backend/app/main.py` (routers + routed 404), `backend/app/core/config.py`
  (`public_site_url`), `backend/requirements.txt` (markdown)
- `backend/tests/test_site.py` (new), `backend/tests/test_errors.py`

- [x] **Contact form (D-061)**: `contact_messages` table, POST handler
      with validation + input echo, honeypot, 5/hour rate limit,
      store-then-email (mail outage never loses an enquiry), admin
      triage at `/admin/messages` (status counts, mark handled/spam/
      reopen, mailto reply), `settings.contact_inbox`. 11 tests.
      Live-verified on the preview server.

### Not done (deliberately)
- `og_image` is a URL; image uploads are out of scope.
- Analytics/tag wiring and CDN self-hosting land in Phase 19 (D-010).

### User approvals
| # | Decision | Approval |
|---|---|---|
| D-056 | Page scope: SEO content hub (8 routes + legal) | ✅ Approved-by-default ("jo sahi lage") |
| D-057 | Content source: DB tables + markdown seed | ✅ Approved-by-default |
| D-058 | Delivery scope: full Phase 15 in one pass | ✅ Explicit ("A") |
| D-059 | Technical design (tables, routes, SEO, admin, tests) | ✅ Approved ("continue, jo sahi lage") |
| D-060 | Implementation result (139 passed, ruff clean) | ✅ Accepted by user ("jo tumhe sahi lage woh kardo") |
| D-064 | Phase 16 implementation (167 passed, ruff clean) | ⏳ Awaiting phase approval |
| D-065 | Flutter account flows (forgot/reset/verify screens) | ✅ Delivered in-phase |
| D-067 | Phase 17 audit: two tenancy defects found | ✅ Approved (audit) |
| D-068 | Phase 17 scope: enforcement first, no payments | ✅ Approved-by-default |
| D-069 | Tenant enforcement slice 1 (176 passed) | ✅ Implemented |
| D-070 | Organizations: members, plans, suspension (188 passed) | ✅ Implemented |
| D-071 | Tenant switcher + default-tenant fix (194 passed) | ✅ Implemented |
| D-072 | Invite by email (205 passed) | ✅ Implemented |
| D-073 | App reads organization_id from /me | ✅ Implemented |
| D-074 | Leaderboard tenant-scoped (207 passed) | ✅ Implemented |
| D-075 | Self-service organizations (213 passed) | ✅ Implemented |
| D-076 | App tenant switcher (85 app tests) | ✅ Implemented |
| D-077 | Phase 17 closed: 213 backend + 85 app = 298 tests | ✅ Verified locally |
| D-078 | Phase 18 scope: RLS + attack tests (roadmap) | ✅ Approved-by-default |
| D-079 | RLS implemented + tested as restricted role (220 passed) | ✅ Implemented |
| D-080 | Attack tests found admin-UI cross-tenant hole; fixed both layers (224 passed) | ✅ Implemented |
| D-081 | Same hole in questions/levels/orgs; convention fixed, attacks proven to discriminate (227 passed) | ✅ Implemented |
| D-082 | Student path scoped: foreign level not served; two false passes caught (228 passed) | ✅ Implemented |
| D-083 | Sweep finished (badges/achievements) + inspect-based guard test (230 passed) | ✅ Implemented |
| D-084 | Partial indexes for active rows; fixed 0007→model drift; EXPLAIN-pinned (235 passed) | ✅ Implemented |
| D-085 | Security headers (CSP/HSTS/framing) + SECURITY_REVIEW.md threat model (241 passed) | ✅ Implemented |
| D-086 | Restore rehearsal scripted + verified (dump→restore→RLS/indexes→counts) | ✅ Verified |
| D-087 | Production startup guard refuses BYPASSRLS role / missing policies (243 passed) | ✅ Implemented |
| D-088 | CI: backend (lint/test/migrations round trip) + Flutter (analyze/test) | ✅ Implemented |
| D-089 | Prod compose + NOBYPASSRLS app role (D-087 item closed with evidence) | ✅ Verified |
| D-090 | Prod nginx (TLS/HSTS/rate zones) + 12 posture tests, mutation-checked | ✅ Verified |
| D-091 | backup.sh (partial-file bug found by running it) + BACKUP_AND_RECOVERY.md | ✅ Verified |
| D-092 | DEPLOYMENT.md runbook (verified/unverified marked) + /readyz contract test | ✅ Verified |
| D-093 | Vendored assets → CSP script-src 'self' (no eval, no CDN) + .dockerignore | ✅ Verified |
| D-094 | Stored XSS in CMS markdown fixed; Alpine CSP build (my own change would have broken it) | ✅ Verified |
| D-095 | Phase 19 closed: CI, prod stack, role split, edge, backups, runbook, vendored assets (294 passed) | ✅ Verified |
| D-096 | Invite token could join the wrong org; token now carries its org (298 passed) | ✅ Verified |
| D-097 | Single-use tokens were a read-then-write race; now a conditional UPDATE (300 passed) | ✅ Verified |
| D-098 | Login limiter: botnet bypass + shared-IP lockout fixed; account lockout recorded not fixed (305 passed) | ✅ Verified |
| D-099 | Refresh rotation was the same guard-free claim; one token made two sessions (306 passed) | ✅ Verified |
| D-101 | A TOTP code could be replayed — same code, two live session families, on both MFA entry points (313 passed) | ✅ Verified |
| D-102 | Invite page was an account-existence oracle by timing (12.8x); message was generic, the work was not (316 passed) | ✅ Verified |
| D-103 | Invite page showed one org/role and `accept_invite` joined another (D-096's other half); page now agrees with the action (321 passed) | ✅ Verified |
| D-104 | Password reset only spent the presented link — an attacker's older link re-took the account after recovery (326 passed) | ✅ Verified |
| D-105 | Offline sync resolved levels with no tenant — a school's own level was `not_found` via sync while the online path returned 201 (330 passed) | ✅ Verified |
| D-106 | Free practice ignored the tenant in the branch next to D-105's — a member got 404 on their own school's topic, online (335 passed) | ✅ Verified |
| D-107 | Admin write routes weren't bound to the caller's tenant — an org owner could invite/suspend/re-role another school (340 passed) | ✅ Verified |
| D-108 | Tenant switcher absent from the dashboard (gate never set `admin_user`); its no-JS fallback 500'd and was the only admin page with unescaped HTML (347 passed) | ✅ Verified |
| D-109 | A crash mid-send left the outbox row `sending` forever — verification/reset mail lost silently; stale claims now requeued (352 passed) | ✅ Verified |
| D-108b | Tenant-switcher page moved from concatenated HTML to a Jinja template — removes the class, not just the instance (354 passed) | ✅ Verified |
| D-110 | A queue drained after a tenant switch posted a school's events under the wrong tenant — quarantined and silently lost; tenant now stamped at enqueue (server: 359 passed; client: `flutter test` 91/91 + `flutter analyze` clean on the user's Mac) | ✅ Verified |
| D-111 | One tenant's 403 aborted the entire drain (other tenant's batch + changes feed never sent) and was misreported as offline; groups now fail independently into a `blocked` state that a forced sync retries (client: 91/91, verified locally) | ✅ Verified |
| D-112 | The new tests opened two `AppDatabase` instances per test (root `setUp` cascades into groups) — drift warned about racy handles six times in a green run; group moved into `main()` | ✅ Verified |
| D-113 | The content cache had no tenant — offline inside school B, school A's topics and questions (with their answer schema) were served from the cache; rows now carry the tenant they were fetched for (schema v4), reads mirror the server's platform-or-tenant visibility, prune is scoped (`flutter test` 96/96 + `flutter analyze` clean locally) | ✅ Verified |
| D-114 | `GET /progress/levels` and `GET /sync/changes` listed every published level/node/question regardless of tenant — other schools' curriculum disclosed to any user; `list_levels` now narrows by tenant (364 passed, 4 of 5 new tests fail on revert) | ✅ Verified |
| D-115 | XP/coin balances, badges and achievements were read across tenants — a student with 100 XP in A and 7 in B saw **7** while acting as A; `last_balance`/`user_badges`/`user_achievements` now narrow by tenant (369 passed, 3 of 5 new tests fail on revert) | ✅ Verified |
| D-116 | Practice sessions were never stamped with a tenant — an open session in school A blocked every new session in B (`409`, and it handed back A's session id); sessions/attempts now carry the tenant, `active_session` narrows, migration 0015 backfills by level (373 passed, 3 of 4 new tests fail on revert) | ✅ Verified |
| D-117 | CI `test` job had been red on every branch: a test imports `yaml` and PyYAML was in no requirements file — pytest exits 2 on the collection error, which read as a broken job. Declared; plus a guard test that every third-party import is a declared dependency (it immediately found `starlette`, imported directly by 14 modules and never declared). 375 passed | ✅ Verified |
| D-118 | The RLS tests had never run in CI: the restricted-role engine was built with `str(url).replace("postgres@", ...)`, which on a password-bearing CI URL replaced the **password** and kept the superuser — so the nine RLS tests (the ones that prove the safety net works) failed at connect. Now built with `URL.set(username=..., password="")`. 375 passed | ✅ Verified |
| D-119 | D-118 let the RLS tests run in CI for the first time, and they failed at once: the restricted role is created with **no password**, which is fine over a unix socket with `trust` but impossible over CI's TCP + `scram-sha-256` (`fe_sendauth: no password supplied`). Now the role gets the same password the superuser URL carries, and the test connects with it. Broken: 1 failed/6 errors; fixed: 9 passed in **both** the socket and the TCP+scram shapes; 375 passed in both | ✅ Verified |
| D-120 | A tenant admin could **edit, unpublish and hard-delete platform content** — the curriculum every school shares — because `get_node(db, id, org)` answers *"may this org see it"* and five **write** paths used it as an ownership check (a tenant sees platform rows by design). Mirror half: `create_node` never set `organization_id`, so a school's teacher created **platform-wide** content that every other school could then edit or delete. Fixed with an explicit `writable_by=` predicate written for the write case (plus `platform_only=` for platform staff), and `create_node` now inherits ownership from its parent. 380 passed on both DB shapes; 4 of 5 new tests fail on revert (the 5th guards against over-correction) | ✅ Verified |
| D-121 | The same defect one layer down: `create_question` set no owner, so a school's question became **platform content**; and the four write paths called `get_question(db, qid)` with no tenant, which resolves to *platform rows only* — so a school admin could not edit another school's question (looks correct) but **could hard-delete the platform's**. `GET /admin/questions` also listed every school's statements and answers. Fixed with the `writable_by` predicate, ownership inherited from the node, and a scoped list. 390 passed both shapes; 6 of 10 tests fail on revert — and the first run showed 6 of 8 passing on buggy code, which is what exposed the bigger hole | ✅ Verified |
| D-122 | The bulk importer was the last unscoped write path: `_resolve_node_path` walked the tree with `get_node_by_slug(db, parent, slug)` — **no tenant at all** — so a school admin typed another school's topic as `node_path` and the row was written into it; and the importer builds its own `Question` rows, so it missed D-121's owner stamp and the result was **platform content** (injected into another school *and* republished to all). Also fixed sibling-slug uniqueness, which was checked globally and refused names the database allows per owner. 394 passed both shapes; 2 of 4 tests fail on revert (the other 2 guard against refusing everything) | ✅ Verified |
| D-123 | Six of twelve findings were one mistake, so the predicate got a mechanical guard: `tests/test_tenant_scope_discipline.py` parses `app/` and requires every lookup in a write-named function to pass `writable_by=`, rejecting the read predicate by name — **including when the tenant is passed positionally**, which is how D-120 was actually written and which the guard's first version missed. On its first run it found two real hits (slug lookups named `organization_id` while meaning ownership) and they were renamed. Demonstrates 8 violations on the D-120-era tree, 2 on the D-122-era tree, 0 now. AST-based: no DB, runs in 0.4 s. 403 passed both shapes | ✅ Verified |
| D-124 | The single-use TOTP guard (D-101) had **two callers out of four**: `mfa_enable` and `mfa_disable` called `pyotp.TOTP(secret).verify()` directly, so enrolment codes were replayable while login codes were not — one code enabled MFA *and then* disabled it inside the same 30s step, and disabling is exactly what an attacker holding a glimpsed code wants. Both now go through `mfa_guard.verify_or_raise`; the module's docstring claim ("exactly one implementation on purpose") is finally true. Two existing tests reused the enrolment code for login and had to be corrected — they encoded the replay as expected behaviour. 407 passed both shapes; 3 of 4 tests fail on revert | ✅ Verified |
| D-125 | Made D-124's question mechanical: an AST scan fails if any module outside `modules/auth/mfa.py` calls `pyotp.TOTP(...).verify`/`.at`, and asserts the number of guard call sites covers all four code-accepting operations. Demonstrated against the pre-fix tree — it names both offending lines — and it has a meta-test on the exact buggy shape. 411 passed | ✅ Verified |
| D-126 | The D-098 lockout weapon was closed on **one of three** credential routes: `/admin/login` and `/api/v1/auth/admin/mfa/challenge` were still IP-only, so an attacker's attempts locked out a *different* admin behind the same NAT, and five wrong codes against one `mfa_token` spent the whole bucket. Fixed with `subject_field` — which itself needed two corrections: the reader was JSON-only (forms silently fell back to IP-only, *the defect wearing the fix's costume*), and `await request.body()` raises `Stream consumed` once a `Form(...)` has parsed it. Now reads `_form` first and **logs** instead of silently degrading. 415 passed both shapes; 2 of 4 tests fail on revert | ✅ Verified |
| D-127 | `SECURITY_REVIEW.md` §5 item 0 named "unlock via verified email" as the answer to lockout and recorded it as a product decision — but it was never built: after 6 wrong passwords a user could complete a **verified password reset** and still get 429, so the documented recovery did not work and the lockout was a free renewable DoS (5 req/min, no way in). `ratelimit.clear(account)` now runs on exactly one event — a completed reset, which proves mailbox control more strongly than the password did. 418 passed both shapes; 1 of 3 tests fails on revert (the other 2 keep it account-scoped and keep re-throttling) | ✅ Verified |
| D-128 | Level write paths (`update_level`, `set_level_status`, `delete_level`) used the **read** predicate `get_level(db, id, org)` — school admin could unpublish and **hard-delete platform levels**, the graded content every school shares. `writable_by=` added, 3 call sites migrated | ✅ Verified |
| D-129 | Same in rewards: `update_badge`, `update_achievement`, `delete_definition` used `get_badge`/`get_achievement` read-scoped, so a school admin **deleted platform badges and achievements**. Found *by the guard itself* once D-128 widened it from a hardcoded 3-name list to AST discovery over `repositories.py` — it reported both functions without being told they existed. 427 passed both shapes; 4 of 9 tests fail on revert | ✅ Verified |
| D-130 | Create paths forgot the owner: `create_level` and the reward save `_admin_save` (behind `/admin/levels/new`, `/admin/badges/new`, `/admin/achievements/new`) built the row with no `organization_id`, so a **school's own content was stored as platform-wide** — published to every school, and (with D-128/D-129) writable-deletable by every school. Fourth module with this defect; fixed with a **structural guard** that walks every constructor of a table carrying `organization_id` and fails if an owner is missing, including through helpers that take `model` as a parameter | ✅ Verified |
| D-131 | `duplicate_question` copied everything about a question **except its owner**, so duplicating a school's question minted a **platform-wide** copy. Found by extending the D-130 sweep to constructors — the sweep found the one remaining site by itself. 6 new tests; 4 of 6 fail on revert; 433 passed on both database shapes | ✅ Verified |
| D-132 | The **read** side of the same mistake: `/admin/levels`, `/admin/levels/new`, `/admin/questions/new` and the question list built their node/level lists with **no tenant**, which resolves to the platform view. A school could create content it then could not see — and the question form offered *only* platform nodes, every one of which D-120 rejects, so the UI had no working route to create a question at all. Fixed with a new guard that fails any catalogue read (`list_all_nodes`, `list_levels`) with no tenant | ✅ Verified |
| D-133 | `_validate_unlock_rule` looked prerequisites up unscoped, so a school's own level came back "Prerequisite level <id> not found" — the one relation levels exist for was impossible to express for exactly the levels the school had just made. Found while setting up D-132's fixture. Tenant passed through both call sites (create + update) | ✅ Verified |
| D-134 | **The learner-facing question leak.** `node_questions` scoped the node with `_visible_to()` and then selected the questions in it with **no tenant** — so a public platform node (the seeded curriculum, the normal case) handed every school everyone else's private questions **including `answer`, the key**. `published_questions_in` did the same for the session builder, and `answer_question` selected the question by id unscoped, so a leaked id could be submitted and scored. Verified live: org-A student read org-B's question with its answer key, started a session on the public node, and the submission came back `200` accepted | ✅ Verified |
| D-135 | `users.view` and `org.manage` are held by **tenant** roles (`org_admin`, `teacher`, `org_owner`), and the pages behind them were written as if only platform staff held them. A school admin saw **every school's users** (email + name) in `/admin/users`, the dashboard and search, could open any user's page, and a school **owner could suspend any account in the product** — which revokes every session, so it is a cross-tenant denial of service. `/admin/orgs` listed every school's name, plan and member count, and `POST /admin/orgs` let a school owner **mint new organizations**. Fixed with `visible_user_ids` / `visible_org_ids` (`None` = platform, as the repositories already spell it) plus a sweep test | ✅ Verified |
| D-136 | `list_badges` / `list_achievements` took no tenant, and `/admin/badges` listed every school's reward definitions. Worse, **`evaluate_rewards` — the grant engine that runs after every completed session — walked them all**, so a badge a school published was granted to *every student on the platform* whose condition matched: one tenant's reward configuration applied to another tenant's users, and to its own users from a foreign school. Verified: school B's badge granted to school A's student. Fixed at the repository plus both call sites (`badges_home`, `evaluate_rewards` ← `session.organization_id`) | ✅ Verified |
| D-137 | The level form's **topic was never validated**. `create_level` used `get_node(writable_by=...)` only to derive the owner, and treated "not yours" as `owner_org = None` — the one value in this schema that means *everybody*. A school admin posting a **platform** topic id, or **another school's**, got the level created as shared curriculum under a name they chose: `level.organization_id == None`, and school B's own `/admin/levels` page then listed it. The level is not editable afterwards by the school that made it (the write predicate correctly refuses platform rows), so it becomes content they can see in their list, cannot touch, cannot remove. `update_level` was worse: it never resolved the topic at all, so a level could be **moved onto another school's topic**, and a dangling id surfaced as an unhandled `IntegrityError` → **500**. Fixed by asking the ownership question before the write and refusing 404 (never a default) | ✅ Verified |
| D-138 | **The verification link burned itself on a plain GET.** `/reset-password` and `/invite` both answer the first request with a page and spend the token on POST; `/verify-email` called `verify_email(...)` from the GET. Mail-security gateways and link previews (Defender Safe Links, Proofpoint, Mimecast, Gmail) fetch every URL in an arriving message before the recipient opens it, so a scanner consumed the single-use token and the person's own click got "This verification link is invalid or expired". Third D-126-shaped finding: the rule applied to two of the three places it applies. Fixed by making the GET render a confirm button and the POST the thing that verifies, plus a sweep that fails any emailed-link GET which calls a state-changing function (AST call analysis — the text-matching version flagged its own docstring) | ✅ Verified |
| D-139 | The full suite went red on a **day of the calendar**, not on a change: `test_gamification::test_streaks_update_on_session_completion` asserted `current_weekly == 1` after a 10-day gap, but `today - 10` crosses **two** ISO week boundaries when the suite runs Mon–Wed and **one** on Thu–Sun. The production rule was right every time — verified exhaustively: the old expression and the exact ISO-week comparison agree on **0 disagreements across 64,605 day-pairs**. The assertion was wrong on **208 of 364 days (Thu/Fri/Sat/Sun)**, and had been green because the suite last ran on a Wednesday. Fixed by deriving the expected value from `_iso_weeks_between(start, today)`. Recorded as: a test that depends on the calendar is not a test | ✅ Verified |
| D-140 | **On the role production is configured to use, nobody could sign in — and once the login was fixed, no request after it worked either.** `users`, `user_roles` and `org_members` are RLS-protected; before a tenant is bound (no GUC) their policies reduce to `organization_id IS NULL`, so `get_user_by_email` returned `None` for every school member and `get_current_user` 401'd every authenticated request. Measured on the suite's own `mathtricks_app` (`NOBYPASSRLS`) role through the real endpoints — `/admin/login` valid credentials **401** (superuser 303), `/api/v1/auth/login` **401** (superuser 200), then after fixing only the login: `/admin/` **303→login form**, `/auth/me` **401**, then **403 Insufficient permissions** once sessions resolved (membership list answered `[]`, so a school admin resolved to the *platform* view). Invisible to the suite because every test connects as `postgres`, which bypasses RLS — and D-087's guard refuses to boot on that role, so the failing configuration was the only deployable one. **Fixed** by naming the window instead of widening the role: migration `0016` adds `OR current_setting('app.identity_unbound', true) = 'on'` to those three tables, `identity_scope` sets it transaction-scoped (re-armed per transaction, since login commits mid-flow) across 13 identity-resolution call sites in 5 modules, and the admin gate now `set_tenant`s what it checks. also the fourth face: `GET /invite?token=<valid>` answered **400 invalid-or-expired** for a real invitation and acceptance was impossible. 17 call sites in 7 modules. 10 tests incl. round-trip and a static call-site guard; reverting `app/` fails 8 of them, plus a **route sweep** (`test_rls_route_sweep.py`, 4 tests) that walks all 39 GET paths as a student and all 26 `/admin` pages as a school admin — it catches the `GET /admin/ -> /admin/login` bounce that #28 shipped | ✅ Fixed (migration 0016 + `identity_scope`) |
| D-141 | **`REQUIRE_ADMIN_MFA` guarded one of the two admin logins.** With the setting on, a `platform_admin` with no MFA enrolled signed in through the admin UI: `POST /admin/login` → **303 → /admin/** and the dashboard **200**, while `POST /api/v1/auth/admin/login` correctly answered **403 mfa_required**. The UI is the surface that reaches `settings.manage`, `secrets.manage` and `feature_flags.manage`, and because the two doors disagreed, an operator who flipped the flag and checked the API would have concluded it worked. Cause: two expressions of one policy (`auth.service.admin_login` asks "enrolled **or** required", `admin/router.login_submit` asked "enrolled"). Second defect behind it: refusing an un-enrolled admin left nothing to challenge them with, so the page offered a code box that could never succeed. **Fixed**: one expression for both doors + a template branch that states the refusal and how to enrol. 4 tests, incl. that *no session is issued* (measured by the dashboard, not the login's status code) and an over-correction guard for enrolled admins | ✅ Fixed |
| D-142 | **The MFA endpoints existed and nothing could reach them.** D-141 made the admin UI honour `REQUIRE_ADMIN_MFA`, which refuses unenrolled admins — and there was no page to enrol on: `GET /admin/mfa` was 404 while `/api/v1/auth/admin/mfa/{setup,enable,disable}` have existed since Phase 4 with **no template ever calling them**. So the deployment item "require MFA for admins" could not be carried out from the product: flipping it locked every admin out of the surface that changes settings, rotates secrets and flips flags. **Fixed** with `/admin/mfa` (enrol with a once-shown key, confirm with a real code, turn off) in the sidebar. Two defects found inside the fix: `mfa_setup` overwrote a live secret and set `mfa_enabled = False` (a silent self-inflicted downgrade/lockout — now `409`, re-enrol via `disable`), and a wrong code re-rendered as "Not enabled" while the pending key was still stored (now "Setup started, not confirmed"). 5 tests; two of them were wrong before the code was (a replayed enable-code, and an assertion over every row in `users`) | ✅ Fixed | | |
| D-143 | **The suite cleared the wrong store when a local Redis was reachable** (test infrastructure). Developer Mac: 251 failed / 257 passed, every failure `429 rate_limited` on login/register/contact — while CI stayed green. `_resolve_backend` prefers Redis when one pings, and the autouse `_reset_rate_limits` fixture cleared only `._memory._hits`: with `docker compose up` (redis published on localhost:6379) the counters lived in **Redis**, survived between tests and runs, and the shared `testserver` IP budget burned after a few logins. **Reproduced**, not assumed — a minimal RESP server on 6379 (note: redis-py 8's `HELLO 3` needs a map reply; a flat array reads as \"unreachable\" and silently falls back to memory, hiding the condition) made the second run of a two-file subset fail 15/20 with signatures identical to the report. **Fixed**: the fixture pins `_backend = \"memory\"` — tests never probe a dev's real Redis. Guard test included; full suite 518 passed **with Redis up and down** | ✅ Fixed | | |
| D-144 | **With `REQUIRE_ADMIN_MFA` on, a correct password could not reach the enrolment page** — the control was a deadlock, not a control. D-141's refusal withholds the admin session; D-142's `/admin/mfa` sits behind that same session; the refusal's advice ("sign in to the app, open the sidebar") was impossible to follow because the app login issues JWTs, not the admin cookie. Fresh install → never enrolls anyone. **Fixed** with an enrolment pass (`typ=admin_enrol`, 30 min, revocable family): correct password + admin role → `/admin/mfa` only. Narrow by construction — `get_admin_user` decodes `admin_web` only (default-deny, no path allowlist), `get_enrol_user` is the one door, and the pass **dies the moment the account enrolls**. API still `403`; audit gets its own `admin_ui_enrol_login` action. 6 tests; swapping the mfa routes back to `get_admin_user` fails exactly the 2 bootstrap tests | ✅ Fixed | | |
| D-145 | **`require_admin_mfa` defaults to True** — the last §5 item that was a code decision. The old default was `False` + a comment ("flip to True once admins are enrolled") that never happens on its own; every fresh deployment inherited the weak posture silently. Safe now because of D-144's bootstrap: correct password lands on `/admin/mfa`, not a locked door. Opt-out (`REQUIRE_ADMIN_MFA=false`) is the deployment decision, not the default. Suite runs with it off via conftest (policy tests turn it on explicitly — otherwise "the policy holds" and "the suite allows it" are indistinguishable); the default is pinned at the pydantic **field**, since flipping it back would be invisible except on the next fresh deploy. Discrimination: field→False fails exactly `test_the_setting_defaults_to_on` | ✅ Fixed | | |
| D-146 | **The restore rehearsal now runs itself.** `BACKUP_AND_RECOVERY.md` §7 first missing item: D-086's script was one a human runs, and "a restore script with no schedule never runs" is the doc's own line. `.github/workflows/restore-rehearsal.yml`: nightly 03:17 UTC (off the hour), `workflow_dispatch`, and on any change to `scripts/**` or itself — an edit nobody exercised cannot hide behind a green badge. Migrates a fresh `postgres:18`, runs the script **inside the `postgres:18` image** because the runner's bundled `pg_dump` is 16 and refuses to dump from an 18 server — the detail that separates a cron that works from one that only looks like it does. ~~Still open, now precise: rehearsing last night's *production* dump~~ — closed by D-149: the rehearsal was run against a production-shaped dump, recorded in §7 | ✅ Fixed | | |
| D-147 | **The lockout had a flat cost and a silent victim.** The per-account budget (D-098/D-126) stopped an attacker at 5/60s — then let them spend it again every minute, forever, on a victim's account, without the owner ever knowing. **Fixed** in two parts: escalating backoff (each tripped window doubles the next — 60→120→240→480, clamped 900s, remembered 1 day, cleared by the D-127 exit) and one owner email per trip per 4h (outbox; ghost accounts throttled but *never* emailed — anti-relay; lookup inside `identity_scope` per D-140; hook injected so core stays free of email imports and a broken notifier cannot eat the 429). Discrimination: backoff off → 3 tests fail; wiring off → email test fails; 18/8 identity-scope allowlist with the reason in SECURITY_REVIEW | ✅ Fixed | | |
| D-148 | **No browser page could request a reset link.** The reset form only completes an emailed link; asking for the link was API-only — so D-127's exit (and D-147's new email) dead-ended for anyone without `curl`. **Fixed**: `GET/POST /forgot-password` shares the `auth_forgot` bucket with the API (one budget, not two), answers byte-identically for known and unknown addresses (tested on `r.text`), validates syntax with the API's `ForgotPasswordIn`. Found alongside: site nav `/login` and `/register` 404 — the routes live in the Flutter app; fixing them is a serve-the-app decision, recorded in D-148, not improvised here | ✅ Fixed | | |
| D-149 | **The rehearsal never touched the real backup.** D-146 proved dump→restore against a database CI created; last night's production dump — the artifact that actually matters — was never restored by anything. **Fixed**: `restore_rehearsal.sh --from-dump FILE` / `--from-latest` (newest `$BACKUP_DIR` dump), with a 26h freshness gate so a dead `backup.sh` cron fails the rehearsal instead of passing it; row counts skipped *and stated* (the source has moved on — comparing them would always fail); CI now runs all three modes; on-host cron `mathtricks-rehearsal` at 03:40 documented in §3. **Found by running, not reading:** `pipefail` + `grep -q` raced `pg_restore` (SIGPIPE) into intermittent false failures — TOC now captured, matched in shell `case`; same for `ls | head`. 9/9 scenarios ×3 runs | ✅ Fixed | | |
| D-150 | **The RTO was an estimate wearing a number's clothes.** §5 promised "measured in minutes" and §7 admitted the figures came from table sizes, not a stopwatch. **Fixed**: `scripts/rto_drill.sh` — clones the DB (TEMPLATE, no alembic coupling), fills `audit_logs` (no FKs, the table that grows) with near-random rows, times dump/restore/verify through the normal rehearsal, prints throughput + projection; every rehearsal now emits a machine-readable `TIMING` line so the number refreshes itself nightly; CI smokes the drill (20k rows) so it cannot rot. **Measured:** 1M rows → 986 MB → 128 MB dump → restore **11 s** (11.6 MB/s); 10 GB ≈ 15 min, 50 GB ≈ 74 min (sandbox, stated with the number). Host drill 2026-12-18 (in-container, API stopped): restore **10 s**, 10 GB ≈ 13.4 min, 50 GB ≈ 66.8 min — §7's "run it there" note closed | ✅ Fixed | | |
| D-151 | **"Sign in" and "Get started" 404'd on every page of the site.** The nav has linked `/login` and `/register` since it was written; neither route existed (found while following D-147's lockout email into the recovery flow — D-148). Not fixed with a login page: accounts live in the Flutter app, and a server-rendered form here would authenticate into nothing. **Fixed** by redirecting to the app (`frontend_base_url` + path) with two guards — same origin (would loop forever) and loopback-target-from-a-real-host (the production default left in place, i.e. app not configured) — both rendering an honest page instead of a broken hop; dev (localhost→localhost:5173) still redirects. Discrimination: routes removed → 3 fail; each guard removed → its test fails | ✅ Fixed | | |
| D-152 | **A fresh deploy 404'd the entire public site.** Routes, templates and markdown all existed (D-057); nothing ever ran the seed except an admin button requiring a person who already knows it exists — DEPLOYMENT's first-boot flow never mentions it, and `test_site.py` hides the gap by seeding in a fixture. Found by sweeping every template `href`/`action` against mounted routes (the sweep that would have caught D-151). **Fixed** at app startup: lifespan runs `seed_all` when `pages` is empty — empty-only (in-place updates would revert an editor's work), one transaction (crash = rollback = next boot retries, no unrepairable half-seed), never fatal (D-144 rule; warning + manual fallback). **Guard**: `tests/test_site_links.py` — route walker through `_IncludedRouter` (fenced ≥140, the D-140 blind-walker trap), template-link extraction (fenced ≥60), pattern/file resolution, live GETs (fenced ≥30, 404/500 fails). Discrimination: seed off → first-boot test fails; `/login` removed → link test fails | ✅ Fixed | | |
| D-153 | **A "still open" that has been closed for a while is as wrong as a "fixed" that isn't.** Closing sweep of every `still open` / `not yet` / `TODO` marker in the docs after #39: SECURITY_REVIEW T8 still called MFA "optional for privileged roles" and confirmation codes replayable (closed by D-141..145 and D-124/125 — both rewritten), PROJECT_DECISIONS D-126 still called backoff and owner notification open (closed by D-147 — annotated), PHASE_PROGRESS D-146 row still awaited its production-dump rehearsal (closed by D-149 — struck), the early known issue still called pg_trgm *and RLS* "not yet executable" (both shipped — rewritten), TESTING_GUIDE claimed "text-search tests are marked/skipped" that never existed (removed), DATABASE_SCHEMA still said pg_trgm "enable in Phase 3" (→ D-154). Left alone on purpose: §5's CAPTCHA/third-party list (current), §7's rclone + prod-drill blockers (genuinely open), Phase-17 "still open" notes (chronology — the next entries close them), Dart versions "by design". Cite-check: 189 distinct backticked file paths resolved — 0 dead (routes, npm-tarball provenance and module-relative shorthands verified by hand) | ✅ Verified | | |
| D-154 | **The Phase-3 search index that "could not be executed" — availability decides, not the calendar.** `DATABASE_SCHEMA.md` promised pg_trgm for admin question search in Phase 3; it sat in Known issues for years because the embedded PG bundle (tests) ships no contrib, so an unconditional `CREATE EXTENSION` would kill every local run. Migration `0017` asks `pg_available_extensions` first: present (prod/CI `postgres:18`) → extension + `ix_questions_statement_trgm` GIN index over `questions.statement` (the admin's `ILIKE '%…%'` stops seq-scanning; queries untouched — only the plan changes); absent (embedded) → clean no-op. **Guard**: `tests/test_trgm_search_index.py` asserts index **iff** extension, plus `USING gin`/column shape when present. Discrimination, split honestly across environments: dummy index without extension → test raises AssertionError (probe); availability guard removed → suite dies with `FeatureNotSupported: extension "pg_trgm" is not available` (probe); the create-branch is CI's half — remove the `CREATE INDEX` and the test fails there. Downgrade drops the index only (an extension with no index of ours is inert). 540 passed, ruff clean | ✅ Fixed (migration 0017) | | |
| D-155 | **The prod compose shared one `DATABASE_URL` between migrations and the app — a design that could not survive contact with a real boot.** Found live: the API refused to start because it inherited the superuser URL (D-087 guard, correct behaviour), and fixing that would have broken the next migration, because alembic inherits the same `.env` value while the app role is *deliberately* denied DDL. `.env.example` already claimed `POSTGRES_OWNER_PASSWORD` is "for the migrate service" — the compose never wired it. **Fixed**: the `migrate` service now sets its own `DATABASE_URL` as `mathtricks_owner:${POSTGRES_OWNER_PASSWORD}` — two roles, one `.env` — and, because YAML merge keys *replace* rather than deep-merge, it repeats the anchor's `ENVIRONMENT`/`DEBUG`/`DOCS_ENABLED` overrides instead of silently dropping them. **Guard**: `tests/test_prod_compose_contract.py` (4 tests, text-level — no Docker in CI): every `DATABASE_URL` literal must live inside the migrate block, migrate must name the owner + documented variable and never the app role, the three overrides must repeat, `.env.example` must keep documenting both. Discrimination: environment block removed → tests fail; api pins its own URL → test fails. 544 passed, ruff clean | ✅ Fixed | | |
| D-156 | **Celery beat could not write its schedule — the prod hardening and the scheduler had never met.** The beat container runs `read_only: true` (D-089 hardening) with only `/tmp` as tmpfs; celery beat's default schedule file is `celerybeat-schedule` in the workdir → `OSError: [Errno 30] Read-only file system` → restart loop, found on the first real `docker-compose.prod.yml` boot. **Fixed** without weakening the hardening: `--schedule=/tmp/celerybeat-schedule` points beat at the one writable path. **Guard**: contract test asserts beat keeps `read_only: true` AND carries `--schedule=/tmp/` — so the fix cannot silently regress into either a crash loop or a loosened rootfs. Discrimination: flag removed → test fails. 545 passed, ruff clean | ✅ Fixed | | |
| D-157 | **Celery services reported a healthcheck they can never pass.** The image's `HEALTHCHECK` curls `localhost:8000/healthz` — right for uvicorn, meaningless for worker and beat, which serve no HTTP: both showed `(unhealthy)` forever while doing their jobs fine, and DEPLOYMENT's "everything healthy" success criterion became unmeetable. **Fixed**: both services set `healthcheck: disable: true` with the reason in a comment — a check that can never pass is noise, and liveness for a celery process is the restart policy's job, not a curl's. **Guard**: contract test requires both blocks to carry `healthcheck:` + `disable: true` (inheritance or a stray re-enable fails). Discrimination: disable removed → test fails. 546 passed, ruff clean | ✅ Fixed | | |
| D-158 | **The deploy host's RTO number now exists.** D-150 left one sentence: run the drill on the production host. Done 2026-12-18 in-container (compose publishes no DB port — by design; API stopped for the TEMPLATE clone): 1 M rows → 985 MB → 128 MB dump, dump 9 s, restore **10 s** (12.8 MB/s), total **19 s**; projection 10 GB ≈ 13.4 min, 50 GB ≈ 66.8 min. §5 carries both machines' numbers; §7's RTO bullet struck. No code — the script and its TIMING contract were already D-150's | ✅ Verified | | |
| D-159 | **TLS material was one `git add` away from the repo.** The prod compose bind-mounts `./certbot/conf` (private keys!) and `.gitignore` had no entry for it — on a real deploy the first `certbot` run would stage keys for commit. Fixed: `certbot/` ignored, and DEPLOYMENT §5 gained the no-domain path (self-signed pair at the exact paths `prod.conf` reads — nginx only needs the files to exist), which is what the local deploy on the Mac used to come up on 443. Docs + gitignore only | ✅ Fixed | | |
| D-160 | **The web target died in `main()`: drift wanted its wasm options.** First `flutter run -d web-server` (Phase 10 always listed Web) crashed with `When compiling to the web, the 'web' parameter needs to be set` from `drift_flutter/src/web.dart` — `driftDatabase(name: ...)` was written for native, where `web:` is optional and ignored; the web conditional export requires it. **Fixed** at the call site: `web: DriftWebOptions(sqlite3Wasm: Uri.parse('sqlite3.wasm'), driftWorker: Uri.parse('drift_worker.js'))` — relative to `web/`, same signature verified across `connect.dart`/`web.dart`/`native.dart`, so one call compiles for every target. Assets = release `drift-2.35.4` (matches pubspec.lock) dropped next to `index.html` on the dev machine (`web/` is local `flutter create` output, never committed). Verified against drift_flutter's source + doc example; the running app on the machine is the proof | ✅ Fixed | | |
| D-161 | **The UI got its design system.** One `_build(brightness)` themes every component (cards, inputs, buttons, dialogs, snackbars, chips, FABs, bottom sheets) with a tuned type scale; geometry still flows only through `AppTokens`, and `AppGradients.brand`/`AppColors.gold`/`violet` join the palette. **Theme mode**: `ThemeCubit` (system → light → dark) persisted via `SharedPreferences`, loaded before the first frame; `ThemeModeButton` cycles it from the AppBar and renders inert without a provider (bare test harnesses). **Celebrations**: `CelebrationLayer.of(context).fire()` + rising-edge `autofire` — confetti on a correct practice answer and every rewards load; entrances via `flutter_animate`, always one-shot so `pumpAndSettle` terminates; `shimmer` only on the browse loading skeleton (the one infinite loop, on a screen no widget test pumps). Added `shared_preferences`, `confetti`, `flutter_animate`, `shimmer`; rejected `google_fonts` (runtime font fetch vs offline-first) and `lottie`. All asserted strings/widget types across the 17 existing test files preserved; new tests cover theme persistence/cycle, both schemes' component themes, and the celebration layer. Verify locally: `flutter analyze` + `flutter test` + run | ✅ Fixed | | |
| D-162 | **pub get refused the whole solve: `json_serializable ^6.15.2` needs Dart ^3.12, the pinned Flutter ships 3.11.** Checked the package repo: tags6.15.0-6.15.2 all declare `sdk: ^3.12.0`; 6.14.1 declares `^3.9.0`. Floor lowered to `^6.14.1` — the solver takes 6.14.1 here and upgrades itself to 6.15.x automatically on a newer SDK. Verified from tag pubspecs; the running `pub get` on the dev machine is the proof | ✅ Fixed | | |
| D-163 | **First analyze/test after the UI pass caught four of my own bugs.** Toolchain moved to Flutter3.50.3 / Dart3.14.3 (`flutter upgrade` — what actually unblocked `pub get`, since go_router18 + json_serializable6.15 need Dart ≥3.12), then `flutter analyze` found: `BlocProvider.maybeOf` doesn't exist in flutter_bloc9 (only throwing `of`) → `AppScope.theme` + `BlocBuilder(bloc:)` per the org-switcher pattern; a silent no-op import patch left `SkeletonList` unresolved → re-anchored; `ConfettiController` has `play()` not `fire()` → documented API kept via extension; new test imported deprecated `flutter/material` → `material_ui`. All four fixed; analyze clean, suite compiles on3.50.3 | ✅ Fixed | | |
| D-164 | **Mobile shell: bottom nav + drawer + Activity + Profile.** `AppShell` wraps the five top-level routes with a Material3 `NavigationBar` and a drawer (hamburger reaches it through an inherited scope that no-ops in bare harnesses); node/practice/auth stay full-screen. **Activity** reads `local_sessions` (offline by construction): totals + accuracy +50 recent runs, empty state points at practice; `ActivityCubit` injectable. **Profile**: identity card (name/email/verified/MFA/org chips), Appearance `SegmentedButton` → `ThemeCubit`, notifications switch (D-166), two-factor status, sign out. Shell widget test drives all five tabs with the existing fake-repo pattern; every pre-existing assertion untouched | ✅ Fixed | | |
| D-165 | **First-run onboarding in the router without breaking the tested redirect.** Three PageView screens (welcome / how-it-works / notifications opt-in) + Skip; flag = `SharedPreferences` `onboarded`, read *synchronously* in the redirect. `buildRouter` gained optional `prefs`: null (all existing tests) = byte-identical redirects; set = signed-out users park on `/onboarding` except the auth forms and emailed recovery links (no deadlocks), finish/Skip → `/login`. Pure `authRedirect` untouched. Two new widget tests: skip path and full three-page path | ✅ Fixed | | |
| D-166 | **Local notifications shipped; FCM deliberately held for a Firebase decision.** `NotificationService` over flutter_local_notifications ^23 (API verified against package source at master): explicit permission flow, one daily streak reminder via `periodicallyShow` + `inexactAllowWhileIdle`. Every entry point no-ops on web, every plugin call is wrapped — a device without notifications degrades, never crashes; state persists in `daily_reminder`; onboarding screen3 = first-run opt-in, Profile = always-on control. Real push needs a Firebase project + `flutterfire configure` + a backend send pipeline — adding the package blind would break the Android build (rclone-style blocked-on-user decision) | ✅ Fixed | | |
| D-061 | Contact form wired (was a silent no-op form) | ✅ Delivered in-phase |

## Phase 16 — Notifications & Account Flows ✅ IMPLEMENTED

### Objective
D-062/D-063: close the release blocker where password-reset and
verification links pointed at a frontend that does not exist, and make
transactional email delivery reliable instead of synchronous.

### Completed tasks
- [x] **Account pages**: `/reset-password` (GET form + POST submit) and
      `/verify-email` (GET), server-rendered with the Phase 15 design
      system, noindex, token kept in a hidden field. Both call the
      existing auth service — no new token logic.
- [x] **Single source of password rules**: `auth/schemas.py` exposes
      `password_problem` / `password_rules_text`; API validators and the
      HTML form both use them.
- [x] **Outbox** (migration 0009): `email_outbox` with status
      queued|sending|sent|failed, attempts, next_attempt_at, last_error.
      `enqueue()` joins the caller's transaction; `drain()` uses
      `FOR UPDATE SKIP LOCKED`, backoff 1m→5m→15m→1h→6h, 5-attempt cap.
- [x] **All mail routed through the outbox**: register, resend
      verification, forgot password, contact form.
- [x] **Workers**: Celery beat `email.drain_outbox` every 60s +
      `scripts/drain_outbox.py` for cron-only installs.
- [x] **Admin**: `/admin/outbox` (filters, counts, attempts, last error,
      drain-now, retry-now) behind `settings.manage` with CSRF + audit;
      contact inbox shows live delivery state.
- [x] **Regression proven**: forgot-password returns 200 during an SMTP
      outage (previously 500).
- [x] **Bug caught by tests**: an edit dropped six public routes and
      duplicated the 404 helper — restored, verified 13 routes.
- [x] **Tests**: 17 new in `tests/test_outbox.py`; auth and contact suites
      updated for the new mechanism. Full suite **167 passed**, ruff clean.

### Files created/changed
- `app/db/models/email_outbox.py`, `app/db/models/__init__.py`
- `alembic/versions/0009_email_outbox.py`
- `app/modules/email/{outbox,admin_router}.py`,
  `app/modules/site/auth_pages.py`
- `app/templates/site/{reset_form,auth_message}.html`,
  `app/templates/admin/outbox_list.html`
- `app/modules/auth/{service,schemas}.py` (outbox + shared rules),
  `app/modules/site/{api_router,admin_router}.py`, `app/main.py`
- `app/workers/email_tasks.py`, `scripts/drain_outbox.py`
- `tests/test_outbox.py` (new), `tests/test_auth_flows.py`,
  `tests/test_site.py`

- [x] **Flutter side (D-065)**: repository + cubit methods, three screens
      (`forgot-password`, `reset-password` hand-off, `verify-email`),
      router entries + `authScreens` guard, "Forgot password?" on sign-in
      and "Resend verification" after registration, `AppScope.publicSiteUrl`
      (`PUBLIC_SITE_URL` define). Tests: 7 new + guard matrix.
      🔎 **Locally verified on the user's machine**: `flutter analyze` →
      No issues found! · `flutter test` → **72/72 passed**. One lint the
      sandbox could not catch was fixed on the way (`prefer_const_constructors`
      in the resend form, commit `8bc5e9f`).

### Not done (deliberately)
- Ads (ad-network + store-policy decision required) and push
  notifications (deferred by PROJECT_VISION §7).
- HTML email templates; plain-text only for now.

### D-167 — UI/UX pro-max pass (skills-driven)
- Explored all4 skill repos; applied ui-ux-pro-max checklist + chart search
  (motion audit lens; zjunlp = biomedical, not applicable).
- Admin: 8 KPIs + 3 charts (Chart.js 4.6.3 vendored, eval-free), mobile
  sidebar, zero inline handlers — `static/admin.js` makes every admin
  confirmation, org switcher, quick-fill and show/hide actually work under
  `script-src 'self'` (they were silently dead).
- Landing: storytelling rewrite (problem → day → proof → CTA), no emoji
  icons, hover/focus/cursor states; SEO + seeded copy untouched.
- Flutter: home story strip + ≥900 px two-column + signed-in account →
  profile; sign-out confirmation popups (profile, drawer).
- Verified: `ruff check .` ✓ · full pytest exit=0 ✓ (incl. static/CSP
  posture tests). 🔎 **Locally verified on the user's machine** (pull to
  `ac72761`): `flutter analyze` → No issues found! · `flutter test` →
  **109/109 passed** — this run also closes the pending D-166-fix
  (`1879afc`) verification.

### D-168 — quiz-hub stage 1 (admin + visual questions)
- `questions.image_url` (0018): form + CSV/XLSX import + API + Flutter
  practice render (offline-safe errorBuilder); https-only, javascript: rejected.
- One-click `questions-template.csv` download (column contract + examples).
- Grouped admin sidebar (7 NAV copies reconciled by id + "More" fallback),
  dashboard quick actions, user-detail Progress card (XP + streaks).
- Verified: ruff ✓ · full pytest exit=0 ✓ (5 new tests: image roundtrip, scheme
  rejection at form/import, template contract). 🔎 **Locally verified on the user's
  machine** (pull to `ba50632`): `flutter analyze` → No issues found! · `flutter test`
  → **109/109 passed**. Migration 0018 on their split-privilege DB needs the owner-role
  override (D-155 `migrate` pattern) — see the reply's command.

**Roadmap queued (needs user inputs — see reply):**
- D-169 gamification+progress deep pass, countdown timer audio, premium
  motion — no external deps.
- D-170 AdMob (banner + rewarded → unlock locked levels) + privacy policy —
  needs AdMob app/ad-unit IDs.
- D-171 Razorpay revenue (plans, checkout, verify) — needs test API keys.
- D-172 FCM + shareable deep links — needs Firebase project (google-services.json).
- D-173 branding (logo/app icon/landing art, generated here) + aspirant
  positioning copy — needs the app-name decision.
- WebGL/three.js: judged NOT needed — Flutter's own animation stack covers
  premium motion on mobile; three.js is web-only overhead.

### D-170 + D-171 — ads + payments (keys delivered by the user)
- AdMob: google_mobile_ads behind a no-op-anywhere facade; home banner
  (demo units, --dart-define swappable); rewarded primitive ready for
  D-169 level unlocks; privacy policy gained the AdMob disclosure.
- Razorpay: /api/v1/payments/{order,verify,entitlement,webhook},
  user_entitlements (0019), HMAC verify + raw-body webhook signature,
  PLANS matched to the pricing card (Plus ₹99/30d), disabled-by-default
  settings, admin user page shows Plus expiry. 6 new tests.
- Verified: ruff ✓ · full pytest exit=0 ✓. Flutter → user rerun.
- Pending: D-171b in-app checkout sheet (razorpay_flutter), D-169
  levels + rewarded unlock, FCM (needs Firebase project), D-173 name.

### D-172 — FCM plumbing
- App: firebase init + permission + token + foreground local notifications
  + background handler; token registered from Home when signed in
  (client-deduped → rate-limit safe); no-op everywhere it cannot work.
- Server: device_tokens (0020, no pgcrypto) + POST /api/v1/push/register
  (auth, upsert-by-token, 30/hour). 2 tests.
- Verified: ruff ✓ · full pytest exit=0 ✓. Flutter → user (pub add
  fallback noted in pubspec if constraints mismatch).
- Awaiting: Firebase **service-account key** → FCM sender (D-172b);
  google-services gradle blocks sent in the reply (android/ is local).

### D-171b — in-app checkout
- razorpay_flutter behind CheckoutService (order → sheet → verify →
  cached entitlement; no keys in the app; web/test no-op).
- Profile "Plus card": ₹99 upgrade / active expiry; home banner hides
  for Plus (privacy-policy ad-free promise).
- Verified: ruff ✓ · full pytest exit=0 ✓ (backend unchanged) ·
  Flutter → user rerun (analyze + test).
- Go-live checklist in PD (D-171c).

### D-169 — levels + countdown audio (mega-scope items 3+4 complete)
- Server: ad-unlock storage+endpoint (0021, idempotent, audited),
  session questions endpoint (was missing), xp/coin on level payload.
- App: Levels screen (ad-unlock, start/replay), server-scored
  LevelSessionPage (resume/locked/results), CountdownTimerBar with
  audio ticks in free practice + levels.
- Verified: ruff ✓ · full pytest exit=0 ✓ (2 new tests) · Flutter →
  user (analyze + test).

### D-172b — FCM sender
- fcm.py: RS256 JWT → OAuth cache → v1 send; unregistered tokens pruned;
  empty settings = 503 push_disabled (no network, like Razorpay).
- POST /push/test → own devices (10/h). .env.example: FCM_* block.
- Verified: ruff ✓ · full pytest exit=0 ✓ (4 push tests) · Flutter → user.
- Awaiting: service-account key (base64) in .env → instant go-live.

### D-173 — global branding (name + logo, admin-editable)
- Launch name **RankAstra** (uniqueness checked: web + npm + pypi clear).
- Server: branding in system_settings (no migration), public
  /api/v1/site/branding, POST /admin/branding (name + logo upload with
  magic-byte/size checks, audited, cache cleared), branding() injected
  into all 11 Jinja hosts; emails/TOTP/Razorpay/push strings read it.
- App: Brand + BrandScope (cache-first bootstrap), BrandLogo on all
  BrandMark surfaces with vector fallback, dynamic name on splash/home/
  onboarding/plus/checkout/push.
- Content: .md sources rewritten to RankAstra (seeded pages stay editable
  in Admin → Pages).
- Verified: ruff ✓ · full pytest exit=0 ✓ (6 new branding tests) ·
  Flutter → user (analyze + test).

### D-174 — aspirant quiz hub (mega-scope item 5)
- Server: /api/v1/math/tree roots += question_count (subtree, published
  only, same visibility filters); test with draft-exclusion proof.
- App: Home slot → _QuizHubSection (gradient subject cards, monogram,
  counts, stagger entrance, /node/:id drill-in) with the browse-card
  fallback (empty/error/no-scope) so pinned strings stay stable.
- New widget tests: hub renders counts + failure falls back (2).
- Verified: ruff 0 · full pytest 0 (test_content green) · Flutter
  user-verified: `No issues found!` + `All tests passed! (115)` (the
  dio adapter `close` miss in home_hub_test fixed in 93da284).

### D-175 — notification tap routing (D-172 polish)
- safePushRoute() whitelist + GoRouter passed into PushService.init;
  FCM open/initial taps and local-notification taps navigate; test push
  carries route "/" (backend test pins it); push_route_test.dart (2).
- Verified: ruff + full pytest → this run; Flutter → user.
