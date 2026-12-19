# PROJECT DECISIONS

Append-only decision log. Previous decisions are never silently overwritten;
changes are recorded as new entries with reasons.

**Status:** Phase 0 — Product Discovery (Approved)

---

## D-001 — Primary Target Audience

- **Date:** 2026-12-08
- **Decision:** Primary audience = competitive exam aspirants. Platform usable
  by everyone (school students, general learners).
- **Reason:** Largest paying segment for calculation-speed products; secondary
  audiences keep long-term retention and content reuse high.
- **Impact:** UX prioritises speed/accuracy; content prioritises calculation
  topics; branding is "exam-friendly", not "exam-only".
- **Approved by:** User (custom response: "specially for aspirants but use
  everywhere").

## D-002 — Core Loop

- **Date:** 2026-12-08
- **Decision:** Hybrid core loop — level-based progression (primary backbone)
  + free practice/timed sprints (secondary), sharing one attempt/reward
  pipeline.
- **Reason:** Levels give retention; free practice lets aspirants jump to weak
  topics. A single pipeline avoids a second fraud surface.
- **Impact:** Phases 7, 8, 11 slightly larger; offline design must handle both
  modes.
- **Approved by:** User (selected "hybrid").

## D-003 — Monetization Priority

- **Date:** 2026-12-08
- **Decision:**
  1. MVP: ads (banner + session-boundary interstitials, frequency-capped)
  2. v1.x: subscriptions ("ad-free + premium" hook; Play Billing/StoreKit)
  3. v2.x: digital products
- **Additional rules:** No interstitials mid-practice; rewarded-ad rewards
  server-verified only; offline practice never requires ads; payment
  verification backend-only.
- **Reason:** Ads monetise from day one with lowest friction and technical
  risk; subscriptions need trust and content depth; digital products need a
  content factory.
- **Approved by:** User ("jo tumhe sahi lagta hai... add krdo").

## D-004 — Multi-Tenancy Sequencing

- **Date:** 2026-12-08
- **Decision:** Tenant scoping (`organization_id`, permission model) designed
  into the schema from Phase 2. Org-facing features ship in Phase 17, not MVP.
- **Reason:** Retrofitting tenant isolation after launch requires painful
  migrations across every table; shipping org features in MVP delays launch
  30–40%.
- **Approved by:** User ("jo sahi lgtaa hai voh add krdo").

## D-005 — Launch Platform Sequence

- **Date:** 2026-12-08
- **Decision:** v1.0 = Android + Flutter Web. iOS = v1.x, after Apple
  Developer account and Mac build availability. Codebase supports all three
  from day one.
- **Reason:** Play Store approval is fast; Web needs no approval; iOS needs
  $99/year account, Mac builder and 1–7 day review.
- **Approved by:** User ("android and web, ios baad main").

## D-006 — MVP Scope

- **Date:** 2026-12-08
- **Decision:** Lean MVP (see PROJECT_VISION.md §7). In: auth, offline
  download/practice, hybrid loop, XP/coins/badges, basic leaderboard, ads,
  CMS-lite, admin foundation. Out: subscriptions, digital products, push
  notifications, full CMS/blog, org SaaS, advanced analytics, store listing
  management, iOS release.
- **Reason:** Full spec at launch delays release beyond the market window and
  inflates Phase 18 testing.
- **Approved by:** User (selected "lean_mvp").

## D-007 — Phase 0 Approval

- **Date:** 2026-12-08
- **Decision:** Phase 0 (Product Discovery) completed and approved; Phase 1
  (System Architecture and Technical Planning) may begin.
- **Approved by:** User ("continue").

## D-008 — Deployment Context

- **Date:** 2026-12-08
- **Decision:** Single VPS + Docker Compose for MVP (FastAPI, PostgreSQL,
  Redis, Nginx, Celery worker/beat on one host; S3-compatible object
  storage). Vertical scaling first; managed DB migration later is a config
  change, not a rewrite. Provider/runbook finalised in Phase 19.
- **Reason:** Most economical option consistent with modular monolith and
  the "economical without sacrificing security" rule; ~$10–20/maah to start.
- **Approved by:** User deferred recommendation ("tumhe jo thik lgtaa hai").

## D-009 — Language Scope (MVP)

- **Date:** 2026-12-08
- **Decision:** English only for MVP (UI + content). Schema carries a
  `language` field from Phase 2 (translation-ready design); Hindi
  translation deferred until the content pipeline is stable.
- **Reason:** 2× content and QA cost otherwise; launch speed.
- **Approved by:** User (selected "english_only").

## D-010 — Pinned Technology Stack (Verified 2026-12-08)

- **Date:** 2026-12-08
- **Decision:** Full stack pinned in SYSTEM_ARCHITECTURE.md §2:
  Python 3.14 · FastAPI 0.165.2 · Uvicorn 0.56.0 · Pydantic 2.14.4 ·
  SQLAlchemy 2.1.10 · Alembic 1.20.1 · psycopg 3.3.9 · redis-py 8.2.0 ·
  Celery 5.7.0 · argon2-cffi 25.1.0 · PyJWT 2.15.1 · Jinja2 3.1.6 ·
  HTMX 2.0.11 · Tailwind 4.3.5 · Alpine 3.17.6 · Chart.js 4.6.3 ·
  Flutter 3.50.2 · Drift 2.35.4. Dart packages pinned at Phase 10 via pub
  resolution against the pinned SDK (no invented versions).
- **Reason:** All versions verified against PyPI/npm/GitHub on 2026-12-08;
  Python 3.14 support confirmed via package classifiers.
- **Approved by:** User ("tuhme jo thik lgtaa hai voh kardo").

## D-011 — Background Job System

- **Date:** 2026-12-08
- **Decision:** Celery 5.7.0 with Redis broker. **arq rejected.**
- **Reason:** arq's PyPI page states "In maintenance only mode" — unsuitable
  for a platform intended to run for many years. Celery is actively
  maintained (5.7.0) and battle-tested; extra weight acceptable on a single
  VPS.
- **Approved by:** User (as part of D-010 stack approval).

## D-012 — PostgreSQL Major Version

- **Date:** 2026-12-08
- **Decision:** PostgreSQL **18** (current minor 18.7), not 19.
- **Reason:** PG 19 was released 2026-11-19 (19 days before this decision) —
  too fresh for a production foundation. PG 18 is ~1 year mature, supported
  to 2030, and standard `pg_upgrade` to 19 remains available later.
- **Approved by:** User (as part of D-010 stack approval).

## D-013 — Offline Local Database

- **Date:** 2026-12-08
- **Decision:** Drift (SQLite) for Flutter offline storage.
- **Reason:** Actively maintained (2.35.4, Nov 2026), typed queries,
  first-class migrations, and works on Android/iOS **and** Flutter Web
  (IndexedDB/WASM). `sqflite` lacks Web support and is rejected.
- **Approved by:** User (as part of D-010 stack approval).

## D-014 — Phase 1 Approval

- **Date:** 2026-12-08
- **Decision:** Phase 1 (System Architecture and Technical Planning)
  completed; SYSTEM_ARCHITECTURE.md and OFFLINE_SYNC_DESIGN.md approved;
  Phase 2 (Database Design) may begin.
- **Approved by:** User ("continue").

## D-015 — Content Hierarchy Model

- **Date:** 2026-12-08
- **Decision:** Flexible tree — single `content_nodes` table with
  `parent_id` + `type` (`category`/`subcategory`/`topic`/`subtopic`).
  Spec's four levels are type values, not separate tables/columns.
- **Reason:** Admin can add deeper or new level types later without schema
  migration; matches spec's "categories are suggested, not fixed".
- **Approved by:** User (selected "flexible_tree").

## D-016 — Phase 2 Approval

- **Date:** 2026-12-08
- **Decision:** Phase 2 (Database Design) completed — DATABASE_SCHEMA.md
  with ER diagrams, all spec entities, indexes/constraints, RLS strategy
  and Alembic migration plan; approved; Phase 3 may begin.
- **Approved by:** User ("continue").

## D-017 — Repository Structure

- **Date:** 2026-12-08
- **Decision:** **Monorepo** — `backend/`, `app/` (Flutter, Phase 10),
  `nginx/`, docs and docker-compose in one repository. Independent CI jobs
  per folder.
- **Reason:** One CI pipeline, one PR for cross-cutting changes, API
  contract always in sync — practical for a small team.
- **Approved by:** User (selected "monorepo").

## D-018 — Phase 3 Implementation Notes

- **Date:** 2026-12-08
- **Decisions:**
  1. **Incremental migrations:** migration `0001` creates `users` +
     `organizations` only; remaining Phase 2 tables arrive with their
     owning phases (auth → Phase 4, content → Phase 6, …). Keeps each
     migration reviewable.
  2. **Email uniqueness:** implemented as `TEXT` + unique index on
     `lower(email)` instead of the `citext` extension — functionally
     identical, zero extension dependency (documented deviation from
     DATABASE_SCHEMA §2.1).
  3. **UUIDv7:** generated in application code (`app/core/ids.py`, RFC 9562)
     — works on the Python 3.11 test floor; stdlib `uuid.uuid7` can replace
     it when runtime is 3.14-only.
  4. **Sandbox verification limits:** the planning sandbox has no Docker/
     PostgreSQL/Redis (package mirrors blocked). Executed here: ruff,
     14 unit tests (1 DB test skipped by design), alembic history + offline
     SQL generation, app import/boot via TestClient. Full-stack verification
     (`docker compose up`, `alembic upgrade head` against PG, readyz=200)
     runs on the dev machine per ENVIRONMENT_SETUP.md — reported honestly,
     not claimed.
- **Approved by:** User ("continue" — phase approval pending, see D-019).

## D-019 — Phase 3 Approval

- **Date:** 2026-12-08
- **Decision:** Phase 3 (Development Environment and Backend Foundation)
  completed and approved; Phase 4 (Authentication and Security Foundation)
  may begin.
- **Approved by:** User ("continue").

## D-020 — Apple Sign-In Timing

- **Date:** 2026-12-08
- **Decision:** Apple Sign-In is **deferred to the iOS release phase (v1.x)**.
  Phase 4 implements Google Sign-In only (server-side JWKS/RS256
  verification, fully tested).
- **Reason:** Apple Sign-In requires an Apple Developer account and app
  capability that only exist with the iOS build (D-005). Implementing it
  earlier would ship untestable code — forbidden by the no-fake-integrations
  rule.
- **Approved by:** User (selected "apple_later").

## D-021 — Authentication Policy Details (Phase 4)

- **Date:** 2026-12-08
- **Decisions:**
  1. Users may log in **before** email verification; `email_verified` is
     exposed on the profile and will gate monetization features later.
  2. Privileged roles (all except `student`) **must** use
     `/api/v1/auth/admin/login`; the student login rejects them with 403.
  3. TOTP MFA is implemented and enforced-capable via
     `REQUIRE_ADMIN_MFA` (default false until admins enroll; flip in
     Phase 5). TOTP secrets stored AES-256-GCM encrypted (ciphertext +
     nonce columns), master key = env-derived, never in DB.
  4. Refresh tokens: opaque, SHA-256 at rest, single-use rotation, reuse
     detection revokes the whole family; access tokens die immediately
     with their family (checked per request).
  5. Password reset revokes all sessions. Rate limits: login 5/min,
     register 5/hr, forgot 3/5min per IP (memory fallback if Redis down;
     documented fail-open).

## D-022 — Test Infrastructure for Services

- **Date:** 2026-12-08
- **Decision:** Full test suite runs against a **real PostgreSQL** started
  embedded via the `pgserver` PyPI package (bundles PostgreSQL 16.2) when
  `TEST_DATABASE_URL` is not provided. Production remains PostgreSQL 18
  (D-012); schema uses only features present in both (no pg18-only DDL;
  app-side UUIDv7).
- **Also:** email tests capture the `log` backend (dev transport, labelled
  as such — SMTP is the real transport); Google tests use real RS256 with
  injected test keys (real crypto, injected JWKS — not a mocked
  verification path).
- **Approved by:** User (recorded with Phase 4 execution).

## D-023 — Phase 4 Approval

- **Date:** 2026-12-08
- **Decision:** Phase 4 (Authentication and Security Foundation) completed
  and approved; Phase 5 (Admin SaaS Foundation) may begin.
- **Approved by:** User ("continue").

## D-024 — Admin Hosting Path

- **Date:** 2026-12-08
- **Decision:** Admin SaaS served on the **same domain under `/admin/`**
  (path-based). Single TLS cert, single Nginx, no CORS, same-origin
  cookies. Subdomain migration later = config change only.
- **Approved by:** User (selected "path_based").

## D-025 — Admin Session Design (Phase 5)

- **Date:** 2026-12-08
- **Decisions:**
  1. Admin web session = HttpOnly cookie (`Path=/admin`, `SameSite=Lax`,
     `Secure` in production) containing a signed JWT (`typ=admin_web`,
     12h) bound to a revocable session-family row — logout/suspend revoke
     instantly (same mechanism as API refresh families).
  2. CSRF protection = Origin-header check on all admin POSTs (must match
     request origin; absent Origin allowed for non-browser clients).
     Forms are plain HTML — work without JavaScript.
  3. MFA second step renders inside the login form (hidden `mfa_token`).
  4. UI assets (Tailwind browser v4, HTMX 2.0.11, Alpine 3.17.6) load from
     pinned CDN URLs — self-host in Phase 19. Admin is authenticated,
     non-SEO, so CDN use does not violate the server-rendered rule.
  5. Secrets vault is write-only end to end: form field, encrypted at
     rest (AES-256-GCM), audit records key + operation only.

## D-026 — Phase 5 Approval

- **Date:** 2026-12-08
- **Decision:** Phase 5 (Admin SaaS Foundation) completed. Approval to
  proceed to Phase 6 (Mathematics Content Engine).
- **Status:** ✅ approved (user replied "continue")

## D-027 — Bulk Import Format (Phase 6)

- **Date:** 2026-12-08
- **Decision:**
  1. Bulk question import supports **both CSV and Excel (.xlsx)** —
     chosen via user selection (`csv_and_excel`).
  2. Both formats flow through **one shared validation engine**
     (`app/modules/content/validators.py`): identical rules for manual
     forms and imports — type-specific answers, option matching,
     difficulty/time/marks parsing, node-path resolution.
  3. Excel support via **openpyxl 3.1.5** (verified on PyPI; requires
     Python ≥3.8) — pinned in `backend/requirements.txt`.
  4. Import is **all-or-nothing**: any invalid row rejects the whole
     file with a row-numbered error report (`row N: …`); valid imports
     insert questions as `draft` with `source="import"`.
  5. Required columns: `node_path`, `type`, `statement`, `answer`;
     optional: `options` (`||`-separated), `explanation`, `hint`,
     `difficulty`, `time_limit_seconds`, `marks`, `tolerance`.

## D-028 — Phase 6 Approval

- **Date:** 2026-12-08
- **Decision:** Phase 6 (Mathematics Content Engine) completed — tree
  CRUD, question bank, CSV+Excel import via shared engine (D-027),
  publishing + versioning, published-only APIs, `content.manage` gates.
  Approval to proceed to Phase 7.
- **Status:** ✅ approved (user replied "continue")

## D-029 — Phase 7 Scope: Progress & Level Unlock Engine

- **Date:** 2026-12-08
- **Decision:** Phase 7 = Progress & Level Unlock Engine:
  1. User progress tracking — practice sessions, immutable per-question
     attempts, level progress rows (best score/accuracy, attempts).
  2. Level unlock rules from `levels.unlock_rule` JSONB —
     `{"mode":"prerequisites","levels":[…]}` and
     `{"mode":"score","level_id":…,"min_score":…}`; no rule = always
     unlocked. Locked state is **derived on read** (never stored).
  3. Server-authoritative unlocks: client can never mark completion —
     offline provisional/confirm flow stays per OFFLINE_SYNC_DESIGN
     (Phase 9).
  4. Free-practice attempt logging (`mode=free` sessions).
  5. Unlock-bypass tests are the phase gate (TESTING_GUIDE).
- **Status:** ✅ approved (ask_user selection: progress_unlock)

## D-030 — Attempt Flow & Level Admin (Phase 7)

- **Date:** 2026-12-08
- **Decision:** Approved by default (user: "jo tumhee sahi lgtaa hai"):
  1. **Session-based flow:** `POST /sessions` (mode `level` | `free`) →
     per-question `POST /sessions/{id}/answer` — server validates the
     answer itself against `questions.answer` (client never submits
     `is_correct`; that is the bypass protection) → immutable `attempts`
     row + session counters → `POST /sessions/{id}/complete` derives
     completion from `min_passing_score` + `min_accuracy_pct` and
     returns newly unlocked levels. Modes `sprint`/`daily_challenge`
     come in later phases.
  2. **Idempotency:** `UNIQUE(user_id, event_id)` on attempts — repeated
     answer submissions return the stored attempt, no double counting.
  3. **Admin levels CRUD** ships in this phase, gated `content.manage`
     (+ CSRF, audited) — consistent with Phase 6 content governance.
  4. `level_prerequisites` table is authoritative for prerequisite
     edges; `unlock_rule.mode` decides how unlock is evaluated (edges
     are written from the rule on save). Cycles rejected at service
     layer.
  5. XP/coin rewards are stored on level config now but **dispensed in
     Phase 8** (gamification ledgers); streaks also Phase 8.
- **Status:** ✅ approved-by-default

## D-031 — Phase 7 Approval

- **Date:** 2026-12-08
- **Decision:** Phase 7 (Progress & Level Unlock Engine) completed —
  session flow, server-validated immutable attempts, derived
  completion + unlocks (prerequisites/score), unlock-bypass gate
  passed, admin levels CRUD. Approval to proceed to Phase 8
  (Rewards & Achievements).
- **Status:** ✅ approved (user replied "continue")

## D-032 — Phase 8 Scope: Core Rewards (Gamification)

- **Date:** 2026-12-08
- **Decision:** Phase 8 = Core Rewards, schema §5 subset:
  1. `xp_ledger` / `coin_ledger` — append-only, `balance_after`
     running balance, `UNIQUE(event_id)` partial index = double rewards
     impossible (the phase gate: duplicate-reward tests).
  2. Phase 7 level `xp_reward` / `coin_reward` actually credited on
     level completion (`reason='level_complete'`, `source_type=
     'session'`, deterministic event_id per session).
  3. `user_streaks` — daily + weekly, updated on session completion
     using **server date only** (`processed_at`/UTC — conflict rules
     per OFFLINE_SYNC_DESIGN).
  4. `badges` / `achievements` definition tables with machine-readable
     `condition` JSONB (supported: `streak_days`, `xp_total`,
     `levels_completed`), granted server-side with idempotent
     `event_id`; unknown condition types are skipped, never awarded.
  5. Missions, challenges, leaderboards are **out of scope** (need
     scheduling/Celery — later phase).
- **Status:** ✅ approved (ask_user selection: core_rewards)

## D-033 — Phase 8 Implementation Defaults

- **Date:** 2026-12-08
- **Decision:** Approved-by-default implementation choices (user
  deferred): streak trigger = session completion (level + free);
  badge/achievement admin CRUD at `/admin/badges` and
  `/admin/achievements` gated `content.manage` + CSRF + audited;
  app endpoint `GET /api/v1/me/rewards` (balances, streak, granted
  badges/achievements); server UTC date for streak boundaries;
  XP is earn-only (CHECK delta > 0); coin spends arrive with the shop
  (reason allowlist already in schema CHECK).
- **Status:** ✅ approved-by-default

### D-034 — PHASE 8 APPROVED (user explicit: "continue")
Core rewards shipped: ledgers + duplicate-reward gate + level reward
crediting + streaks + badges/achievements + admin CRUD + /me/rewards
API. pytest 88 passed, ruff clean, commit `537e8bc`. → Phase 9 open.

### D-035 — PHASE 9 SCOPE: Offline Sync Foundation (recommended, see user prompt)
Sync contracts from OFFLINE_SYNC_DESIGN.md: provisional→confirmed flow,
idempotent event ingest, conflict rules. Confirm with user before build.

### D-036 — PHASE 9 SCOPE: Offline Sync Foundation — contracts + ATTEMPT ingest
(user answer: "jo tuhje sahi lagta hai voh kardo" → approved-by-default
of recommended option). sync_events table (idempotent), POST
/api/v1/sync/events batch with per-event results (ATTEMPT → server
session+attempt+completion+rewards via existing engines; PREFERENCE
applied; PROGRESS/ANALYTIC ack+store), GET /sync/status, GET
/sync/changes full-state snapshot (progress/unlocks/rewards/content
versions). Download-ticket (object storage) + Flutter sync engine =
later phases.

### D-037 — PHASE 9 DEFAULTS (approved-by-default)
Changes endpoint returns FULL per-user state (not deltas — payload is
tiny; `since` accepted as client watermark, documented). seq stored per
event, ordering enforced by client batching (no server-side seq
rejection in MVP; device_id stored for future). Rejected events kept in
table as quarantine record (status=rejected + reason), never retried
blindly. PREFERENCE allowlist: timezone (IANA validated), preferred_
language (pattern validated), settings (shallow JSON merge).

### D-038 — PHASE 10 SCOPE: Flutter Foundation (user selected "full_scaffold")
Full app/ foundation per SYSTEM_ARCHITECTURE §4.1: pubspec with
GitHub-verified version constraints (Drift 2.35.4 exact per D-010),
analysis_options, main.dart, router/theme/DI skeleton, core/network
(Dio + auth interceptor), core/database (Drift + sync_queue table),
secure-storage wrapper, connectivity service, README with exact local
commands + smoke test. Sandbox has no Flutter SDK and pub.dev is not
reachable → `flutter pub get` / `build_runner` / `flutter analyze` /
`flutter test` run on the USER'S machine; that pub resolution against
Flutter 3.50.2 IS the approved compatibility check (SYSTEM_ARCHITECTURE
§2.4 pinning policy). Nothing will be claimed as executed here.

### D-039 — PHASE 10 DEFAULTS (approved-by-default)
No codegen output committed (build_runner runs locally; README step).
DI = constructor injection + InheritedWidget (no get_it/provider — not
in approved package list). Base URL via --dart-define=API_BASE_URL
(default http://localhost:8000). Token refresh interceptor is a
callback hook, full refresh flow lands with the auth feature (later
phase). Feature folders created as documented placeholders (.gitkeep).

### D-040 — PHASE 10 DART PACKAGE CONSTRAINTS (verified via GitHub 2026-12-08)
pub.dev unreachable → every direct dep verified against GitHub
releases/tags (host allowed), constraints use the verified version as
the minimum (pubspec.lock will carry exact resolved pins after the
user's local `flutter pub get`, per SYSTEM_ARCHITECTURE §2.4):
- bloc ^9.2.3 · flutter_bloc ^9.1.3 · hydrated_bloc ^11.0.2
  (felangel/bloc releases)
- dio ^5.11.1 (cfug/dio release dio_v5.11.1)
- drift 2.35.4 (exact, D-010) · drift_dev ^2.35.3 (latest tag;
  no 2.35.4 tag exists) · drift_flutter ^0.3.1 · sqlite3_flutter_libs
  ^0.5.42 (simolus3 repos)
- go_router ^2.5.2 (csells/go_router — the go_router repo in this
  GitHub view; highest tag v2.5.2)
- flutter_secure_storage ^11.2.0 (mogol/flutter_secure_storage)
- json_annotation ^4.12.0 · json_serializable ^6.15.2 ·
  build_runner ^2.17.1 (google/json_serializable.dart,
  dart-lang/build tags)
Deferred: freezed (highest tag v2.1.0 — too stale to risk the
resolution; add with the first codegen feature), flutter_lints
(repo unverifiable → analysis rules written explicitly), and
connectivity_plus (not found in this GitHub view; not in the approved
§2.4 list) — connectivity arrives with the sync-engine feature.

### D-041 — PHASE 10 APPROVED (user explicit: "continue")
Flutter foundation scaffold committed (`2874b27`): verified pins
(D-040), structure per §4.1, DI/theme/network/Drift+SyncQueue, smoke
test authored. Local pub/analyze/test run remains the user's machine
step (README sequence). → Phase 11 open.

### D-042 — PHASE 11 SCOPE: Flutter Auth feature (user selected "auth")
Login/Register against Phase 4 contracts (POST /auth/login,
/auth/register, /auth/me session bootstrap), AuthCubit (approved bloc
stack), token persistence, route guard (unknown → splash, unauth →
/login, auth → /), logout, and the D-039-pending refresh-token flow
(401 → single-flight refresh → retry once). No new backend endpoints.

### D-043 — PHASE 11 DEFAULTS (approved-by-default)
- No MFA screens in the student app: the backend forces privileged
  accounts to the admin login (admin_login_required), so student
  accounts never hit mfa_required in this flow.
- Forgot/reset password stays web-only for now (token arrives by
  email link to frontend_base_url; deep-link handling later).
- Register success shows the server message + "Go to sign in" (no
  auto-login; email verification is encouraged but login does not
  require it — verified server-side).
- Session restore: GET /auth/me with the stored access token; the
  interceptor's refresh handles expiry transparently.

### D-044 — PHASE 11 APPROVED (user explicit: "continue")
Auth feature committed (`c844577`): contracts wired, refresh flow
(D-039) delivered, auth-aware guard, 15 tests authored (local run
pending). → Phase 12 open.

### D-045 — PHASE 12 SCOPE: Core Loop online (user selected "core_loop")
Content browsing (GET /math/tree, /math/nodes/{id}) + free practice
session UI (Phase 7: start/answer/complete/abandon) + completion
rewards display (XP/coin/streak/badges via /me/rewards). Blocs +
datasources + injected-cubit testability. Offline (Drift content
cache + sync engine + provisional UI) = next phase, when the loop
exists to feed it. Levels UI stays out (later phase).

### D-046 — PHASE 12 DEFAULTS (approved-by-default)
UUIDv4 event ids generated in Dart (no uuid package — local helper).
Answer feedback comes from the SERVER response (online loop); local
answer checking arrives with the offline phase. Widget tests use
minimal test routers + injected fake cubits (AppScope/codegen avoided
in tests).

### D-047 — PHASE 13 SCOPE: Offline (client half of OFFLINE_SYNC_DESIGN)
Approved via "continue" against the Phase 12 report's proposal:
1. Content cache (Drift): cached nodes/questions, cache-aside browsing
   — browse + practice questions work offline once visited/fetched.
2. Sync engine (core/sync): SyncQueue drain → POST /sync/events in
   batches with per-event results (acked/duplicate → delete, rejected →
   quarantine with reason), exponential backoff + jitter, single-flight,
   triggers = app start / resume / after-practice / manual (no
   connectivity package — D-040), GET /sync/changes → apply watermark +
   last_sync_at.
3. Offline practice: local session (client uuid) + local verdicts
   (answer schema checked client-side — the D-046 deferred piece),
   ATTEMPT events enqueued per answer (complete flag on the last),
   provisional result with "will sync" banner; server confirms on the
   next successful drain.
4. Sync status surface (§9): pending count + last-synced on Home,
   manual "Sync now".

### D-048 — PHASE 13 DEFAULTS (approved-by-default)
- Drift schemaVersion 2: + cached_nodes, cached_questions,
  local_sessions, app_prefs (KV: device_id, last_watermark,
  last_sync_at) + sync_queue.last_error.
- Changes "apply" MVP = watermark + last_sync_at only (content
  staleness badges come with the download-packages phase).
- Provenance: no fake XP offline — free practice awards no XP online
  either (server truth), so provisional results show real accuracy and
  hide badges until synced.
- Connectivity detection = last-drain outcome (documented
  approximation until connectivity_plus is verifiable).
- SyncTransport abstraction so the engine is unit-testable with a
  fake; Drift-backed tests use NativeDatabase.memory() and run after
  local build_runner (D-038 boundary unchanged).

### D-049 — PHASE 14 SCOPE (selected)
- Gamification UI: show Phase 7/8 rewards in the app — balances,
  streaks, badges, achievements + a learner leaderboard.

### D-053 — GO_ROUTER PIN CORRECTION (^2.5.2 → ^18.2.0, test failures)
- Local `flutter test`: go_router 2.5.7 FAILS TO COMPILE on Flutter
  3.50 (`class GoRouter extends ChangeNotifier with NavigatorObserver`
  — NavigatorObserver is no longer mixable), breaking all widget
  tests. D-040 checked tags on csells/go_router (archived, last tag
  v2.5.2, 2022) — the maintained package lives in flutter/packages
  and pub lists 18.2.0 (verified from its pubspec at HEAD).
- go_router 18.2.0 API (verified from flutter/packages source):
  `GoRouterRedirect = FutureOr<String?> Function(BuildContext,
  GoRouterState)` (2 params), `GoRouter implements RouterConfig<…>`
  (so `routerConfig:` works again), `state.uri` / `state.pathParameters`
  (no `location`/`params`).
- Fixes: redirect `(context, state)` + `state.uri.path`;
  `state.params` → `state.pathParameters`; routerConfig restored in
  main + test `_app()` helpers.

### D-054 — MATERIAL_UI MIGRATION + TEST ROUND-1 FIXES (local flutter test: 45 pass / 8 fail)
- `flutter pub add material_ui:'^1.11.0'` succeeded locally (resolved
  1.13.0) → migrate every `package:flutter/material.dart` import to
  `package:material_ui/material_ui.dart` (D-052b completed); dep
  recorded in pubspec.
- answer_check: `_choiceKey` now case-insensitive (key AND text) —
  the offline mcq text-match test failed on `'Three'` vs `'three'`.
- sync tests: transport now counts ATTEMPTS (postCalls before the
  network throw); single-flight test enqueues a real event and parks
  the opportunistic drain on the gate (was asserting against an empty
  queue).
- fake practice repo: `forcedTotalQuestions` now applied in
  `startFree` (the nested-content guard test needs the session total
  to differ from the question list — the field previously only
  affected `complete()`).

### D-052 — ANALYZE ROUND-1 FIXES (local flutter analyze, 40 issues)
- go_router 2.5.x API corrections: `redirect` takes a single
  `GoRouterState` (typedef `GoRouterRedirect = String? Function(
  GoRouterState)`); `GoRouter` is not a `RouterConfig` → wire
  `MaterialApp.router` with `routerDelegate` + `routeInformationParser`
  (go_router's own example pattern) — applied in main + all widget
  tests via a local `_app()` helper.
- `auth_interceptor`: single-flight refresh field typed
  `Future<_TokenPair>?` (was `Future<String?>?`).
- `sync_queue.client_timestamp` is a DateTime column → enqueue parses
  the ISO string instead of inserting a String.
- `rewards_repository_impl`: dropped nonexistent `ApiPaths.base`,
  explicit `get<dynamic>` (strict-inference), direct entries parse.
- practice cubit: `await begin()` (unawaited Future in try block);
  removed unused test import.
- DEFERRED (D-052b): `package:flutter/material.dart` is deprecated in
  Flutter ≥3.47 in favor of `package:material_ui/material_ui.dart`
  (15 non-fatal info-level notices). The `material_ui` package's
  origin could not be verified from this sandbox (pub.dev blocked,
  no matching GitHub org repo) — migrate after a local
  `flutter pub add material_ui` trial. Infos are non-fatal for
  `flutter analyze` (only errors/warnings are).

### D-051 — SQLITE3_FLUTTER_LIBS PIN CORRECTION (local pub get)
- Local `flutter pub get` failed: drift_flutter ^0.3.1 depends on
  sqlite3_flutter_libs ^0.6.0+eol (conflict with the D-040 pin
  ^0.5.42). Verified from GitHub pubspecs (pub.dev unreachable):
  drift_flutter 0.3.1 forces ^0.6.0+eol — "sqlite3 package migrated
  to hooks; 0.5.x must not be used"; sqlite3_flutter_libs 0.6.0+eol
  is an intentional EOL stub ("not used anymore — update to
  package:sqlite3 3.x"). D-040 verified tags existed but could not
  cross-check inter-package constraints (pub.dev blocked); local pub
  resolution (§2.4) is the authority, as documented.
- Fix: pubspec `sqlite3_flutter_libs: ^0.6.0+eol`.

### D-050 — GAMIFICATION UI MVP DEFAULTS (approved-by-default)
- Rewards screen on the existing `GET /api/v1/me/rewards` contract
  (xp_balance, coin_balance, streak{current/longest/weekly/
  last_activity_date}, badges[], achievements[]).
- Backend gap filled minimally: `GET /api/v1/leaderboard` (auth
  required) — XP earned in the last N days (default 7, cap 30),
  top N (default 10, cap 50), response `{days, entries:[{rank,
  name, xp}]}`, **display names only** (no emails/ids).
- App: `features/rewards/` (models, repository, cubit, page),
  `/rewards` route, Home entry "My rewards"; leaderboard section
  fails soft (rewards still render if leaderboard errors).
- Tests: backend endpoint tests (seeded ledgers, window filter,
  auth); app model/cubit/widget tests with in-memory fakes.

### D-055 — PHASE 14 LOCAL VERIFICATION ✅ (user run, 64/64)
Local `flutter analyze` → **No issues found** (D-052 batch retained).
Local `flutter test` → **64/64 passed**, three rounds of diagnosis:

- Rounds 1-5 blamed the wrong layer (spinner, `pumpAndSettle`,
  `scrollUntilVisible`, viewport size). The instruments were the fix:
  step markers showed **every test body finished ('done') before the
  timeout**, so the hang was never an assertion.
- **Root cause:** `addTearDown(cubit.close)` → bloc's `close()`
  awaits the state controller's futures, which belong to the widget
  test's fake-async zone. The framework awaits `addTearDown` futures
  *outside* that zone, so the future never completes and the test
  blocks until its timeout (10 min by default, then the next test
  fails with `'!inTest': is not true` because the previous test never
  released the binding).
- **Rules adopted:**
  1. Widget tests dispose inside the body
     (`pumpWidget(SizedBox.shrink())` + `cubit.close()` + `pump()`),
     never in `addTearDown`.
  2. A widget closes only a cubit it constructed itself
     (`_ownsCubit`); injected cubits belong to the caller (D-046).
  3. Tests that need off-screen content use one `drag`, not
     `scrollUntilVisible` or a mutated test viewport.
  4. Hang triage uses `debugPrintSynchronously` step markers plus a
     short per-test `Timeout` while investigating; both are removed
     before merge (debug scaffolding is not shipped).
- Diagnostic checks recorded: `RefreshIndicator` disposes its
  controllers cleanly (exonerated); `Cubit.emit` is synchronous and
  guarded by `_emitted`.

### D-049 — PHASE 14 FORMALLY APPROVED ✅
- User approved Phase 14 (Gamification UI) after local verification
  (analyze clean, 64/64 tests, D-055) — reply: "continue".
- Phase 14 closed: backend 100 passed + ruff clean; app analyze clean
  + 64/64 tests. No further Phase 14 work queued.

---

## PHASE 15 — PUBLIC WEBSITE (SEO-FIRST) · DISCOVERY

### D-056 — PAGE SCOPE: SEO CONTENT HUB (option C, approved-by-default)
- User reply: "tumhe jo sahi lgtaa hai voh kardo" → recommended option C
  adopted (approved-by-default, D-003/D-004 precedent).
- Pages at launch (8 routes): Home, Features, Pricing, About,
  Contact, Blog index, Blog article, FAQ + Legal (Privacy/Terms).
- Rationale: Phase 15 exists for SEO (SYSTEM_ARCHITECTURE §5 —
  crawlable HTML, canonical, OG tags, sitemap/robots). A blog is the
  organic-traffic engine the D-003 monetisation ladder needs; building
  the shell now means copy can ship without a re-architecture.
- Confirmed from repo: no CMS tables exist yet (33 tables, no
  `pages`/`blog_posts`), `app/static/` is not mounted, templates exist
  only under `templates/admin/` → Phase 15 is a fresh build.

### D-057 — CONTENT SOURCE: HYBRID (option C, approved-by-default)
- DB tables are the source of truth (`pages`, `blog_posts`), and markdown
  files under `backend/content/` seed them so the site launches with real
  copy before the editor is used.
- User reply: "jo sahi lgee" → recommended hybrid adopted.

### D-058 — PHASE 15 DELIVERY SCOPE: FULL (option A, user explicit)
- User chose **A**: full Phase 15 in one pass — CMS tables + migration,
  markdown seed, public routes + templates for all 8 pages, sitemap.xml /
  robots.txt, SEO meta (canonical, OG, JSON-LD), admin CMS editor, tests.
- No deferred slice; admin editing ships with the site.


### D-059 — PHASE 15 TECHNICAL DESIGN (proposed, awaiting approval)
**New dependency:** `markdown==3.11.4` (verified on PyPI; pure-Python,
no transitive deps). Used to render seeded markdown bodies.

**Database (migration 0008, two platform-owned tables):**
- `pages`: id, slug (unique), title, meta_description, og_image_url,
  body_md, body_html, status (draft|published), is_system (bool — the
  8 launch pages are system routes, not deletable), published_at,
  created_at, updated_at. Index on (status), unique(slug).
- `blog_posts`: id, slug (unique), title, excerpt, meta_description,
  og_image_url, body_md, body_html, status, author_id (FK users,
  nullable, RESTRICT), published_at, created_at, updated_at.
- Both are platform-owned (no organization_id) — the public site is
  single-brand for now; tenant sites stay a Phase 17 concern (D-004).

**Routes (public, no auth, no /api prefix — SEO paths stay clean):**
`/`, `/features`, `/pricing`, `/about`, `/contact`, `/blog`,
`/blog/{slug}`, `/faq`, `/privacy`, `/terms`, plus `/sitemap.xml` and
`/robots.txt`. Unknown slug → real 404 page with correct status code.

**Rendering:** Jinja2 templates under `templates/site/`; one `base.html`
carrying meta (title, description, canonical, OG, Twitter), JSON-LD
(Organization + WebSite on home, Article on posts, FAQPage on FAQ,
BreadcrumbList elsewhere). Markdown rendered at **save/seed time** into
`body_html` (never at request time) and marked safe in templates.
Pinned CDN assets reused from the admin shell (Tailwind browser 4,
HTMX 2.0.11, Alpine 3.17.6 — D-010), self-hosted in Phase 19.

**SEO mechanics:** absolute canonical URLs from a new
`settings.public_site_url`; `sitemap.xml` generated from published rows
with lastmod; `robots.txt` disallows `/admin` and `/api` and points to the
sitemap; published-only queries everywhere (drafts never leak).

**Admin CMS editor:** `/admin/pages` and `/admin/blog` list + create/edit
forms reusing the existing pattern (permission gate, CSRF origin check,
audit log, 303 redirects). Gated by a new `cms.manage` permission,
seeded/migrated for existing admin roles in the same migration.

**Seed:** `backend/content/site/*.md` with YAML-ish front matter
(`title`, `slug`, `description`, `status`) + `python -m app.seed_site`
(or a CLI task) to upsert. Idempotent by slug, so it is safe to re-run.

**Tests:** public route rendering + 404s, SEO meta/canonical/JSON-LD
presence, sitemap/robots correctness, draft isolation, admin editor
CRUD + permission + CSRF, markdown rendering (sanitisation check:
raw HTML in md must not execute), seed idempotency.

### D-060 — PHASE 15 IMPLEMENTATION ✅ (backend suite 139 passed, ruff clean)
Delivered in one pass (D-058):
**Data** — migration `0008`: `pages` + `blog_posts`, platform-owned,
draft/published check, unique slug indexes, (status, published_at)
indexes for the sitemap query. Cached `body_html` so markdown is parsed
at write time, never per request.
**Rendering** — `markdown==3.11.4` (verified on PyPI, no transitive
deps). Raw HTML in markdown is neutralised before rendering, so a CMS
author cannot inject markup; autolinks (`<https://…>`) still work.
**Routes** — `/`, `/features`, `/pricing`, `/about`, `/contact`, `/faq`,
`/privacy`, `/terms`, `/blog`, `/blog/{slug}`, `/sitemap.xml`,
`/robots.txt`. Clean SEO paths, no `/api` prefix.
**SEO** — `settings.public_site_url` drives absolute canonicals; every
page carries description, canonical, Open Graph, Twitter card and
JSON-LD (Organization + WebSite on home, BreadcrumbList elsewhere,
Article on posts, FAQPage on FAQ). Sitemap lists published rows only
with `lastmod`; robots disallows `/admin`, `/api`, `/docs`.
**Draft isolation** — every public query filters `status='published'`;
drafts 404 on their own slug, are absent from the blog index and the
sitemap. Covered by tests.
**404 behaviour (behaviour change)** — unmatched *site* paths now render
an HTML 404 page (`noindex`); `/api`, `/admin` and asset requests keep
the JSON envelope. `tests/test_errors.py` updated accordingly: the old
assertion pointed at a site path, which is now HTML by design.
**Admin CMS** — `/admin/pages`, `/admin/blog` (+ new/edit/delete,
re-run seed). Reuses the Phase 5 pattern: `cms.manage` gate (already
seeded in 0002), `csrf_origin_check` on writes, `write_audit` with
before/after, 303 redirects, slug/title/length validation. System pages
can be unpublished but never deleted.
**Seed** — `backend/content/site/{pages,blog}/*.md` with front matter;
`seed_all()` is idempotent by slug; also exposed as a button in the
admin editor. 8 pages + 3 articles ship with the phase.
**Tests** — `tests/test_site.py` (38): public routes, SEO head, JSON-LD
per page type, absolute canonicals, sitemap/robots, draft isolation,
404 split, markdown escaping + autolinks + plain_text, front-matter
parsing, seed idempotency and coverage, admin CRUD/validation/delete
guard/seed endpoint, and the `cms.manage` permission gate over real seed
data. Full backend suite: **139 passed** (was 100), ruff clean.
**Not done (deliberately)** — no image uploads (og_image is a URL),
analytics/pixel wiring, and CDN assets are still pinned-CDN (self-host in
Phase 19, per D-010).

### D-061 — CONTACT FORM WIRED (defect closed)
A live form that silently does nothing is a defect, not a deferral, so it
was closed in the same phase.
- **Table** `contact_messages` (migration 0008 now creates it): name,
  email, subject, message, `status` ∈ new|handled|spam, `source_path`,
  `ip_hash` (SHA-256 truncated — never the raw IP), `emailed_at`.
- **Handler** `POST /contact`: validates name/email/message length,
  re-renders the page with the error **and the user's input** (no retype),
  commits the row **before** emailing, then mails the team inbox via the
  existing pluggable sender (`log` in dev, `smtp` in prod). A mail failure
  is logged and `emailed_at` stays null — the enquiry is never lost.
- **Anti-abuse**: hidden honeypot field (bots get a fake success and
  nothing is stored) + `rate_limit("contact", 5/hour)` from the Phase 4
  limiter.
- **Success semantics**: 200 re-render (not a redirect), so a refresh
  cannot silently resubmit.
- **Admin triage**: `/admin/messages` lists by status with counts, one-click
  mark handled/spam/reopen (`cms.manage` + CSRF + audit), and a mailto
  reply link.
- **Config**: `settings.contact_inbox` (default `hello@mathtricks.local`).
- **Tests**: 11 new (stored-message assertions, three validation cases with
  input echo, honeypot silence, rate limiting, admin list + triage, auth
  gate, mail-outage survival). Suite: **150 passed**, ruff clean.
- Verified live against the preview server: valid submit → "Message sent",
  invalid → inline error, honeypot → fake success.

---

## PHASE 16 — NOTIFICATIONS & ACCOUNT FLOWS · DISCOVERY

### D-062 — PHASE 16 SCOPE: NOTIFICATIONS + ACCOUNT-COMPLETION LOOP
Roadmap check first (no invented scope): the repo defines Phase 17
(tenant SaaS), 18 (security/perf), 19 (deploy/ops) explicitly, but says
nothing about Phase 16. PROJECT_VISION §7 lists what the MVP still owes:
**ads**, polish of existing surfaces, and account-lifecycle completeness.
(Push notifications are explicitly deferred post-launch; the CMS item is
already done in Phase 15.)

Audit of the existing backend found a **release blocker**, not a
nice-to-have: `POST /auth/forgot-password` and the verify-email flow mail
a token link to `settings.frontend_base_url`, but **no client route
exists to consume it** — a user who forgets their password cannot recover
the account at all. Emails also fire synchronously inside the request, so
an SMTP hiccup turns a password reset into a 500.

Scope chosen (recommended, approved-by-default per user's "continue"):
1. **Account-completion loop** — server-rendered, mobile-friendly pages
   for `/reset-password?token=…` and `/verify-email?token=…`, wired to
   the existing auth service (no new token logic, no fake integrations).
2. **Reliable email dispatch** — a small outbox so request handlers never
   block on SMTP, with retry/backoff and an admin-visible failure list.
   `log` backend keeps working for local dev.
3. **Notification preferences (minimal, honest)** — a per-user
   transactional-email preference is *not* added, because transactional
   mail must always send; instead the outbox exposes delivery status so
   support can answer "did the mail go out?".
4. **Tests** for every one of the above.
NOT in scope: ads (needs an ad-network decision and store policy review —
a separate, approved phase), push notifications (deferred by vision),
marketing/bulk email.

### D-063 — PHASE 16 TECHNICAL DESIGN (for approval)
**Outbox table** `email_outbox` (migration 0009): id, to_email,
subject, body_text, template_key, status (queued|sent|failed), attempts,
next_attempt_at, last_error, sent_at, created_at. Index on
(status, next_attempt_at).
**Dispatch**: `app/modules/email/outbox.py` — `enqueue(...)` inserts a
queued row inside the caller's transaction (so a mailed link and the row
that grants it commit together); `drain(limit)` claims due rows with
`SELECT … FOR UPDATE SKIP LOCKED`, sends via the existing pluggable
sender, and records sent/failed with exponential backoff
(1m→5m→15m→1h→6h, max 5 attempts). Callable from a Celery beat task
(celery_app already exists) and from a management script; tests call it
directly.
**Auth wiring**: `auth/service.py` swaps `get_email_sender().send(...)`
for `outbox.enqueue(...)` at all four call sites, preserving current
behaviour for the `log` backend via the drain step.
**Public token pages** (server-rendered HTML, same design system as
Phase 15): `GET /reset-password?token=…` → form (new password + confirm),
`POST` → existing reset service, then a success page; `GET
/verify-email?token=…` → verifies and shows the result (expired/invalid
states get honest messages). Tokens are never echoed back in the page.
**Admin surface**: `/admin/outbox` — filter by status, attempt count,
last error, "retry now" action (cms/permission-gated, audited).
**Tests**: enqueue-in-transaction (rollback ⇒ no row), drain success,
failure ⇒ backoff + attempts, max-attempts ⇒ failed, skip-locked
concurrency, reset-page happy path + invalid/expired token, verify page,
admin list/retry + permission gate, and a regression that forgot-password
returns 200 even when SMTP raises.

### D-064 — PHASE 16 IMPLEMENTED ✅ (backend 167 passed, ruff clean)
**Blocker closed.** `/reset-password` and `/verify-email` now exist as
server-rendered pages, so the links the auth service mails actually lead
somewhere. Before this, a user who forgot a password had no recovery path.
- `GET /reset-password?token=…` → form (noindex, token only in a hidden
  field); `POST` runs the existing `auth_service.reset_password`
  (single-use token, all sessions revoked) and shows a success page.
- `GET /verify-email?token=…` verifies via the existing service and
  reports invalid/expired honestly.
- Password rules were duplicated in the new form, so they now live once in
  `auth/schemas.py` (`password_problem` / `password_rules_text`) and the
  API validators call them — one source of truth.
**Transactional outbox** (migration 0009, `email_outbox`):
- `enqueue()` inserts inside the caller's transaction, so a mail and the
  token it carries commit or roll back together; SMTP is never touched on
  the request path. All four auth call sites and the contact form now use it.
- `drain()` claims due rows with `FOR UPDATE SKIP LOCKED`, sends via the
  existing pluggable sender, records sent/failed, and applies exponential
  backoff (1m → 5m → 15m → 1h → 6h) with a 5-attempt cap. Runs from a
  Celery beat task (`workers/email_tasks.py`, every 60s) or
  `scripts/drain_outbox.py` for cron-only deploys.
- Verified regression: `POST /auth/password/forgot` returns 200 even when
  SMTP raises — previously a mail outage surfaced as a 500.
**Admin** `/admin/outbox`: status filter + counts, attempts, truncated
last error, "send due now", per-row "retry now" (`settings.manage` +
CSRF + audit). The contact inbox now shows live delivery state instead of
the removed `emailed_at` column.
**Bug found and fixed during the work** — an edit to `site/api_router.py`
silently dropped six routes (`/faq`, `/privacy`, `/terms`, `/blog`,
`/blog/{slug}`, `/sitemap.xml`) plus duplicated the 404 helper. Caught by
the site suite; routes restored and the file re-verified (13 routes).
**Tests** — `tests/test_outbox.py` (17): enqueue rollback semantics,
forgot-password survival across an SMTP outage, drain success/backoff/
attempt-cap/skip-locked, `retry_now`, reset happy path + single use +
weak/mismatched password + bad token, verify happy path + reuse,
missing-token pages. Existing suites updated for the new mechanism: the
auth tests now read tokens from the outbox (the log-scraping helper is
gone), and the contact tests assert a queued row instead of `emailed_at`.
Full suite **167 passed** (was 150), ruff clean. Live-verified on a
preview server: reset form renders with rules, missing token → 400,
site pages still 200, `/admin/outbox` still gated.
**Deliberately not done** — ads (needs an ad-network + store-policy
decision), push notifications (deferred by the vision), bulk/marketing
mail, and email templates beyond plain text.

### D-065 — FLUTTER ACCOUNT FLOWS (Phase 16 app side)
The backend pages exist (D-064), but a student living in the app had no
way to reach them, so the app side was completed in the same phase.
- **API surface**: `ApiPaths.forgotPassword` (`/api/v1/auth/password/forgot`),
  `verifyEmail` (`/api/v1/auth/verify-email`), `resendVerification`
  (`/api/v1/auth/resend-verification`); three new `AuthRepository` methods
  with a `_post` helper reuse — no new networking layer, no new packages.
- **`AuthCubit`**: `requestPasswordReset`, `verifyEmail`,
  `resendVerification`. They deliberately never touch `AuthStatus`: asking
  for a reset link must not sign anyone in or out. Errors and notices reuse
  the existing `submitting`/`error`/`notice` fields instead of a parallel
  state class.
- **Screens** (`features/auth/presentation/`):
  - `ForgotPasswordPage` — email form → generic "check your email"
    confirmation with an explicit note that the message is identical
    whether or not the account exists (no account enumeration).
  - `ResetPasswordPage` — where a reset link lands *inside* the app. It
    explains the hand-off and shows the web URL instead of asking for the
    password: changing a password from a deep link would mean holding the
    one-time token in app state, and the same backend rules already live on
    the web page. This mirrors how mature apps hand off.
  - `VerifyEmailPage` — auto-verifies a token from a link, and falls back to
    a resend form when someone opens it manually.
- **Routes**: `/forgot-password`, `/reset-password`, `/verify-email`, all
  added to the `authScreens` set in `authRedirect` so they stay reachable
  while signed out (previously anything unknown bounced to `/login`) and
  send signed-in users back into the app.
- **Entry points**: "Forgot password?" on the sign-in screen; "Resend
  verification email" on the post-registration screen.
- **Config**: `AppScope.publicSiteUrl` (+ `PUBLIC_SITE_URL` define,
  defaulting to the API origin) so the hand-off screen can show a real URL.
- **Tests**: `test/account_flows_test.dart` (7) — send + generic
  confirmation, invalid email never calls the server, server error keeps
  the form, token auto-verify, resend path, expired-token message; plus
  `router_redirect_test.dart` gained the three-route guard matrix.
  Tests follow D-055: cubits closed inside the body, no `pumpAndSettle`.
- Python sanity over the app tree: brace/paren balance, imports-before-
  declarations, no stale references. **`flutter analyze`/`flutter test` are
  still user-run (§2.4)** — not claimed here.

### D-066 — PHASE 16 CLOSED ✅ (local app verification)
`flutter analyze` → **No issues found**; `flutter test` → **72/72 passed**
on the user's machine, at commit `8bc5e9f`. Backend remains **167 passed**
with `ruff check .` clean.
- Totals: **239 automated tests** (167 backend + 72 app) across the project.
- The one lint the sandbox could not see (`prefer_const_constructors` on the
  resend form's `Text`) was found and fixed on the real toolchain — which is
  exactly why §2.4 keeps Flutter runs on the user's machine. Sandbox-side
  grep heuristics under-report this rule, so **no sandbox check substitutes
  for `flutter analyze`**.
- Phase 16 delivered: account-completion pages (`/reset-password`,
  `/verify-email`), durable `email_outbox` with backoff and admin surface,
  and the app-side entry points (forgot / reset hand-off / verify + resend).
- Deliberately not done: ads, push notifications, HTML mail templates,
  per-user transactional opt-out.

---

## PHASE 17 — MULTI-TENANT SAAS (ORGANIZATIONS) · DISCOVERY

### D-067 — WHAT THE SCHEMA ALREADY OWES US (audit, before writing code)
D-004 put tenancy in the schema from day one. Audit against the shipped code:

| Piece | State |
|---|---|
| `organizations`, `users.organization_id` | ✅ modelled + migrated (0001) |
| `roles`, `permissions`, `role_permissions`, `user_roles.organization_id` | ✅ modelled + migrated + seeded (0002) |
| `org_members`, `organizations.branding/settings`, status `trial` | ❌ no feature reads them |
| `subscription_plans` + `organizations.plan_id` FK | ❌ never created (blank comment in the model) |
| `content_nodes.organization_id` | ⚠️ column exists, **`/api/v1/math/*` ignores it** |

**Two real defects found, not invented scope:**

1. **Cross-tenant privilege escalation.** `get_user_role_keys` and
   `get_user_permission_keys` join `user_roles` *without* looking at
   `user_roles.organization_id`, and `get_current_user` never selects a
   tenant. So an `org_owner` grant in tenant A silently satisfies
   `require_permission("content.manage")` for **every** request, in every
   tenant, and on the platform admin surface. The column that D-004
   introduced is currently decorative — which is worse than not having it,
   because it *looks* enforced. RBAC filters must be tenant-aware **before**
   an admin UI is allowed to hand out org-scoped grants.
2. **Cross-tenant content leak.** `/api/v1/math/nodes/{id}` and
   `/nodes/{id}/questions` filter on `status`/`deleted_at` but not on
   `organization_id`. Any signed-in student who knows or guesses a node UUID
   reads another school's private content.

### D-068 — PHASE 17 SCOPE (recommended; approval-by-default per "jo tumhe sahi lgta hai")
Ordered so that nothing hands out a grant the enforcement cannot honour:

1. **Tenant-context enforcement (security first).** `RequestContext` carries
   the active `organization_id` (from the user's membership, resolved per
   request, `X-Organization-Id` respected only when the user is a member).
   `get_user_role_keys` / `get_user_permission_keys` take that context:
   platform-scope grants (`organization_id IS NULL`) still apply everywhere,
   org-scope grants apply **only inside their tenant**. `require_permission`
   and the admin gate both go through it. Tests prove tenant A's owner
   cannot satisfy a permission in tenant B.
2. **Content visibility.** API reads become `platform content OR my org's`;
   detail/questions routes check the same rule. Admin content lists gain an
   org filter so a tenant admin only sees their own tree.
3. **Organizations as a feature.** `org_members` model + migration (the
   DATABASE_SCHEMA table that was never created), org CRUD on the admin
   surface (`org.manage`), member invite/role-assign/remove, org status
   (`trial`/`active`/`suspended`) with suspended tenants refused at login.
4. **Subscription plans (schema only, honest).** `subscription_plans` table +
   the FK the model already claims, plan assignment on the org page. **No
   payment provider** — billing needs a vendor decision and PCI/PII review;
   pretending to bill is worse than not billing.
5. **Tenant isolation test suite** — the item `TESTING_GUIDE.md` promised for
   Phase 17: two orgs, prove read/write isolation across content, members,
   roles, and admin pages.

Deliberately out: payments/invoicing, per-tenant branding on the public
website, per-tenant email domains, SSO, usage metering.

### D-069 — PHASE 17 SLICE 1 IMPLEMENTED: TENANT ENFORCEMENT
The two defects from D-067 are closed and both were real, not theoretical:

**1. Privilege escalation (fixed).** `get_user_role_keys` /
`get_user_permission_keys` now take the active tenant: platform grants
(`organization_id IS NULL`) apply everywhere, org grants apply only inside
their org. Passing `None` is the platform-only view — the narrow one — so an
`org_owner` row can never satisfy a platform-scoped check.
- `RequestContext`-side resolution lives in `auth/deps.py`:
  `resolve_organization()` reads `X-Organization-Id`, **validates membership**
  (403 if not a member, 400 if malformed), auto-selects a sole membership,
  and caches the result on `request.state` so a permission check and the
  handler can never disagree.
- `/auth/me` now reports `organization_id` so the app can tell tenant
  content from platform content.
- The admin cookie surface goes through `require_admin_permission`, which
  resolves the org the same way (`get_admin_organization`: sole membership,
  else platform view).

**2. Cross-tenant content leak (fixed).** `/api/v1/math/*` applies
`_visible_to(org)`: platform content **plus** my org's. Another tenant's
node returns **404, not 403** — a 403 would confirm the UUID exists.
Admin `/admin/content` is scoped the same way, with `?scope=platform` for
the read-only platform view.

**3. Third defect found while testing (the interesting one).** Making RBAC
tenant-aware broke *who may log in*: admin login and the admin session
resolver both called `get_user_role_keys(db, user_id)`, which is now the
platform-only view, so every `org_owner` was refused by the very surface
built for them. Fixed with two small, explicit helpers that are **not**
permission sources: `get_admin_role_keys` (platform rows + privileged
org-scoped rows) answers "may this account hold an admin session", and
`get_all_user_role_keys` stays for the login-time privileged check. Login
happens before a tenant exists — that question is inherently
tenant-independent; enforcement never uses either helper.

**Tests:** `tests/test_tenant_isolation.py` (9) — org grant invisible
outside its tenant, platform grant visible everywhere, header validation
(403/400), sole-membership auto-select, `/me` platform scoping, student
blocked from another tenant's node *and* its questions (404), tree
composition both ways, tenant admin page scoped, privileged-without-
`content.manage` refused. **Backend now 176 passed** (was 167),
`ruff check .` clean.

**Still open for Phase 17 (D-068 §3–5):** `org_members` table + invite/role
management UI, `subscription_plans` + FK, org status enforcement
(trial/suspended at login), tenant switcher for multi-org staff.

### D-070 — PHASE 17 SLICE 2 IMPLEMENTED: ORGANIZATIONS AS A FEATURE
The tables DATABASE_SCHEMA.md promised were missing; they exist now and are
wired to behaviour.

**Schema (migration 0010).**
- `subscription_plans` + the FK on `organizations.plan_id` the model has
  claimed since Phase 2. Seeded `free`/`school`, **both at zero price** —
  no payment provider is integrated, so nothing pretends to bill (D-068 §4).
  The admin page says "catalogue only".
- `org_members` (org, user, role_key, status, invited_by, joined_at) with
  FK cascade, unique (org, user) and the status set from the schema doc.
- `organizations.status` finally constrained to `active|trial|suspended`.

**Membership is deliberately modelled twice, and documented so.** `user_roles`
is the *authorization* fact; `org_members` is the *roster* fact. They are
written together by `orgs/service.py` — a roster row with no role grants
nothing, and a role with no roster row would be invisible on the members page.
This is exactly the split that made the D-067 escalation invisible, so the
service enforces it in one place instead of trusting each caller.

**Lifecycle rules (service, not router).**
- Adding/removing/changing a member rewrites the org-scoped `user_roles` row
  in the same transaction. "Removed" means **no grants at all** in that org.
- **Last owner guard:** an org can never lose its final owner by removal or
  demotion — otherwise nobody could manage it again.
- `suspended` tenants are checked **on every request**, not at login, so
  suspending a school ends live sessions instead of waiting out a 12-hour
  token. Proven by test: a token that works immediately returns
  `403 org_suspended` after the status change, and works again on reactivate.

**Surface.** `/admin/orgs` (list + create), `/admin/orgs/{id}` (status, plan,
members, roles), all behind `org.manage` + CSRF origin check, every write
audited. Nav entry added to all six admin navs.

**Tests:** `tests/test_orgs.py` (12) — create/list, slug validation and
duplicates, seeded plans are genuinely free, owner added with roster *and*
grant, add/remove keeps grants in sync, last-owner guard fires with the owner
unchanged, removal allowed when a second owner exists, suspension blocks live
tokens, plan assign/clear, unknown plan rejected.
**Backend now 188 passed** (was 176), `ruff check .` clean.

**Still open for Phase 17:** tenant switcher for multi-org staff, invite-by-
email (needs an outbox template + accept token), self-service org signup,
per-tenant branding on the public site, real billing.

### D-071 — PHASE 17 SLICE 3 IMPLEMENTED: TENANT SWITCHER
Multi-org staff could switch tenants only by sending `X-Organization-Id` by
hand; the admin UI had no notion of "which school am I in".

**Mechanism.** The choice lives in an `admin_org` cookie scoped to `/admin`
(same lifetime/scope as the admin session, `httponly`, `samesite=lax`). It is
a **UI preference, not an authorization fact**: `resolve_admin_tenant`
re-validates membership on every request, so a stale or forged value can only
fall back to a tenant the user genuinely belongs to — never widen access.
A cookie rather than `?org=` on every link: six nav bars and ~30 pages would
otherwise carry it forever.

**A fallback that had to change (found by test).** The first implementation
defaulted multi-org users to the platform view when no choice was made. That
is the *narrow* view, so it looked safe — but an `org_owner` holds no platform
grants, so a two-school teacher landed on a **403 on the pages their role
exists for**. Default is now the user's first membership in a stable order
(always a real membership, so still can't over-grant); platform is a
deliberate choice or the no-membership case. Explicit
`X-Organization-Id`/cookie `platform` still selects it.

**Surfaces.**
- `POST /admin/switch-org` (CSRF-checked) sets the cookie and redirects back;
  `next` is restricted to `/admin…` paths, so it cannot become an open
  redirect. Non-members and garbage values are ignored, never 500.
- `GET /admin/switch-org` renders a plain form for `<noscript>`.
- `base.html` grows a "Working in" select + status badge, fed by
  `admin_scope(request)` — one helper, cached on `request.state`, injected by
  every admin router's `_page` (all seven), so new pages get it for free.

**Tests:** 6 new in `tests/test_tenant_isolation.py` (15 total) — cookie
selects a member tenant, a foreign tenant is ignored, the cookie actually
changes what `/admin/content` lists, open-redirect attempts land on `/admin/`,
a garbage cookie leaves the dashboard working, and no session ⇒ login
redirect. **Backend now 194 passed**, `ruff check .` clean.
Live-verified: login → `/admin/content` shows both orgs, switch to A,
`selected` attribute follows, explicit platform works.

### D-072 — PHASE 17 SLICE 4 IMPLEMENTED: INVITE BY EMAIL
Until now an org admin could only add **existing accounts** by typing an
email into a members box — there was no invitation at all, and no way to bring
someone in who had not already registered.

**Flow.** `POST /admin/orgs/{id}/invite` writes, in one transaction:
roster row `invited` + a single-use `org_invite` token (7 days) + a queued
outbox email. `GET/POST /invite?token=…` on the public site is where the link
lands.

**Pending invitations grant nothing.** `_sync_grants` only writes a
`user_roles` row for `status == "active"`, so an invited person holds **no**
permissions until they accept. A pending roster row that already granted
access would be a hole the moment an admin mistyped an address.

**The page asks for a password, and that is deliberate.** The website has no
end-user session (people sign in through the app, and the invitation was
mailed to an address, not a browser). The alternatives were worse: a
"set a password from a link without logging in" path would be a second
authentication mechanism shaped exactly like phishing. So the page verifies
the account's email + password on the spot — the token decides *which*
invitation, the password decides *who you are*, and the two must agree.

**Account-existence oracle, closed twice.** First pass returned
`403 "This invitation is for another account"` when a stranger's credentials
met someone else's token — which confirms a live invitation exists for that
address. Now it returns the same generic `400 invalid or expired` as any bad
token. The test asserts the *specific* sentence is absent, not just the status
code, which is how the leak was caught after the status was already right.

**Unknown addresses are refused with guidance** rather than creating a ghost
user (`auth_tokens.user_id` is NOT NULL, and inventing users for invitations
would pollute every count and login path). Message says "ask them to sign up
first". Declining changes nothing; the token simply expires.

**Surfaces.** Invite form on `/admin/orgs/{id}` (`org.manage` + CSRF, audited),
`/invite` + `/invite/decline` public, rate-limited 10/5min per IP, `noindex`.

**Tests:** `tests/test_invites.py` (11) — mail queued + roster `invited` with
no grants, accept with the right password grants the role, wrong password does
not consume the token, another account cannot spend it, single use, expired
link refused, unknown token, no ghost users, no double invite, decline is
inert, `org.manage` required.

**Test-isolation fix.** Invitations left queued mail behind and
`test_outbox.py::test_drain_sends_due_email` started failing **only in the
full suite** (`drain()` is global by design and the stray rows stole its
`limit` slots). Fixed on both sides: that test now purges due rows before it
runs, and the invite suite cleans its `org_invite` mail afterwards.

**Backend now 205 passed** (was 194), `ruff check .` clean. Live-verified:
invite → link → landing (org name, password field, noindex) → accept → role
granted.

### D-073 — APP READS THE TENANT (small, so the API change is not invisible)
Phase 17 moved authorization to a per-tenant model, and `/auth/me` now
reports `organization_id` (D-069). The Flutter app ignored the field, which
would leave a student unable to tell which school's content they are seeing —
and any future tenant switcher would have no field to switch.

`AuthUser` gained an optional `organizationId` (`null` = platform content).
Only parsing changes: no new request, no new screen, no new dependency, and
existing `const AuthUser(...)` call sites stay valid because the parameter is
optional. App tests remain **72** — nothing to add for a field read, and
`flutter analyze`/`test` stay on the user's machine (§2.4).

### D-074 — PHASE 17 SLICE 5: LEADERBOARD IS TENANT-SCOPED
Continuing the tenant audit past content, the next public surface was the
leaderboard — and it had the same shape of bug: `/api/v1/leaderboard` ranked
**every learner on the platform**, ignoring `organization_id` entirely. Two
consequences, only one of them obvious:
- **Disclosure:** a student at one school saw display names and activity
  levels of every other customer's students.
- **Product:** "top of the school" was impossible to express, which is the
  only ranking a teacher cares about.

Fix: `service.leaderboard(..., organization_id=…)` filters on
**`xp_ledger.organization_id`**, the column the schema already carried —
not a join to `users.organization_id`. The ledger records the tenant the XP
was *earned in*, so the answer stays correct if a learner later moves between
schools, and a platform-scoped grant cannot smuggle extra XP into a school
board. The response echoes `organization_id` so the app can label the board.

**Related gap closed:** `users.organization_id` (the denormalised "home
tenant") was only ever set on the *invitation* path, so a member added
directly by an admin never got it. `add_member` now points it for every
active membership, and never overwrites an existing different one — first
membership wins, so the pointer is stable rather than flipping on unrelated
edits.

**Tests:** 2 new in `tests/test_tenant_isolation.py` (17 total) — a school
board contains own-tenant learners only (higher-XP rival from another tenant
absent, platform XP excluded from the total), and a learner with no
membership gets the platform board. Two test-quality fixes surfaced on the
way: the XP fixture needed the real `balance_after`/`source_type` ('attempt',
not 'practice'), and test users shared one display name, which would have made
any isolation assertion vacuous.

**Backend now 207 passed** (was 205), `ruff check .` clean.

### D-075 — PHASE 17 SLICE 6: SELF-SERVICE ORGANIZATIONS
Until now only a platform admin could create a school, so a teacher had to
email someone. `POST /api/v1/orgs` is the app-facing path; `GET /api/v1/orgs`
lists what the caller belongs to.

Three deliberate restrictions, each with a reason:
- **Created orgs are `trial` on the free plan.** Nothing charges anyone
  (D-068 §4), so "trial" is the honest state: it expires into a conversation,
  not a bill.
- **One org per account, for now.** `users.organization_id` is a single home
  tenant and the leaderboard filters on it (D-074); letting one click create
  five schools would leave four unreachable. The second attempt is a clear
  `409 already_in_org`, not a silent orphan.
- **The creator becomes `org_owner` through the same roster+grant
  transaction** as the admin page, so there is no path that creates an org
  nobody can administer. Verified by test: the new owner can immediately use
  `X-Organization-Id` and holds `content.manage`.

Slug rules are shared with the admin path (`validate_slug`), so a slug taken
by an admin-created org is refused for self-service too. A trial org appears
on `/admin/orgs` with its `trial` badge — a trial nobody can see is a lead
nobody can convert.

**Tests:** 6 new in `tests/test_orgs.py` (18 total) — trial + owner + live
permissions, second org refused, taken slug refused, auth required, slug
validation, and visibility to a platform admin.

**Backend now 213 passed** (was 207), `ruff check .` clean. Live-verified:
create → 201 trial/org_owner → `/me` reports the tenant with `content.manage`
→ second attempt 409.

### D-076 — APP TENANT SWITCHER (Phase 17, app side)
The backend has been tenant-aware since D-069 and self-service since D-075,
but the app could not act in a tenant at all: it never sent
`X-Organization-Id`, so every request was platform-scoped. A teacher who
owned a school saw **platform content and a 403-free empty view** — the data
was correct and completely useless.

**Transport.** `TokenStorage` gained `active_organization_id`, and
`AuthInterceptor` attaches it as `X-Organization-Id` on every request.
It lives beside the tokens **on purpose**: the choice is session state, so
`clear()` wipes it with the tokens and the next person on the device never
inherits someone else's school. Absent header = platform view, which is the
narrow one.

**Reconciliation in `AuthCubit.loadOrganizations()`.** A stored id that no
longer matches a membership is **discarded rather than sent** — the server
would answer 403 and the app would look broken instead of falling back. One
membership auto-selects (a single-school teacher should never have to pick);
several with nothing stored stay platform-scoped until a choice is made.
`selectOrganization` refuses an id the account does not hold, so the UI cannot
even offer it.

**Switching has to invalidate data, or the feature is a lie.** The content
tree and rewards screens load once on entry, so after a switch they would
keep showing the previous school. Rather than couple three features to
`AuthCubit`, `AuthCubit` takes an optional `onTenantChanged` callback and
`main.dart` wires it to a `TenantChangeBus` (`AppScope.tenantChanges`) that
those pages listen to. `loadOrganizations` deliberately does **not** notify —
nothing changed yet — and a rejected switch doesn't either, so pages do not
refetch on every app start.

**UI.** `OrganizationSwitcherAction` in the Home app bar: hidden with no
memberships (most users), a static label with one (the information matters,
the interaction does not), a menu with several. A suspended tenant is listed
and marked rather than hidden — hiding it would make a teacher think their
school vanished.

**Tests.** `test/organization_switcher_test.dart` (10): no switcher without
orgs, single membership as a label, menu + switch, platform option clears,
stale stored id discarded, valid stored id kept, two memberships default to
platform, unknown switch ignored, failing tenant list does not break the app,
logout clears the choice, plus three notification tests (switch notifies
once, load does not, rejected switch does not). App total **72 → 82**.
`flutter analyze`/`flutter test` remain **user-run** (§2.4).

### D-077 — PHASE 17 CLOSED ✅ (local verification)
`flutter analyze` → **No issues found**; `flutter test` → **85/85 passed** on the
user's machine at commit `fa3b9be`. Backend remains **213 passed**,
`ruff check .` clean.

**Project totals: 298 automated tests** (213 backend + 85 app), up from 239
when Phase 16 closed.

**One compile error escaped to the user, and the lesson is the important part.**
`fix(app): hand tenantChanges down to MathTricksApp` — the bus was a local in
`main()`, but `AppScope` is built in `MathTricksApp.build()`, where that local
is out of scope. Nothing caught it:
- the sandbox has no Dart SDK (§2.4), so no type check exists here;
- **no test constructs `MathTricksApp`** (it needs Drift + secure storage +
  network), so the suite could not fail.

Rule adopted: after touching wiring code (`main.dart`, `AppScope`, router
construction) run a **structural check** — every constructor parameter has a
field, is passed by the caller, and every argument a parent passes is a real
parameter of the child. That check is what confirmed the fix, and it is
cheaper than a false "all good".
Second rule, already in use: **any new widget must be constructed by a test**.
`OrganizationSwitcherAction` has 10 tests that build it for real, which is why
its own wiring errors would have been caught.

---

## PHASE 18 — SECURITY & PERFORMANCE (discovery)

### D-078 — WHAT THE ROADMAP ACTUALLY ASKS FOR (audit first)
Roadmap check before inventing anything. Phase 18 is named in
`SYSTEM_ARCHITECTURE.md` §8/§9 and `DATABASE_SCHEMA.md` §11/§12:
1. **RLS as defense-in-depth** on tenant-owned tables, with
   "cross-tenant attack tests" as an explicit **Phase 18 gate** (§12, §9).
2. Index/ANALYZE review after real load (§11) — nothing to do yet, there is
   no real load.
3. Threat model + security review before production (§8, pre-prod).

So this phase is **RLS + the attack tests**, not a grab-bag. Items deliberately
not touched: payments hardening (needs a vendor, D-068), CDN/WAF (deploy, Phase
19), load testing (no production dataset to test against).

### D-079 — RLS IMPLEMENTED AS A REAL SAFETY NET
**The trap I hit first.** Migration `0011` enables RLS on all 12 tenant tables
and the entire existing suite still passed. That is not reassurance, it is a
warning: the test database connects as `postgres`, which is **superuser and
`BYPASSRLS`**, so the suite was structurally incapable of noticing whether the
policies existed at all. A green suite here proves nothing.

**So the tests connect as a restricted role.** `tests/test_rls.py` creates a
throwaway `mathtricks_app` role (`LOGIN NOSUPERUSER NOBYPASSRLS`), asserts the
assumption (`rolbypassrls is False`) before testing anything, and then checks
what Postgres itself returns.

**Policy shape** (identical on every table):
```sql
USING (
  organization_id IS NULL                                              -- platform
  OR organization_id = NULLIF(current_setting('app.organization_id', true), '')::uuid
) WITH CHECK (same)
```
Directories chosen on purpose:
- **No setting ⇒ platform rows only**, never everything. A missing context is
  the *narrow* view, which is the same direction the repositories already take.
- **`WITH CHECK` = `USING`**, so a scoped session cannot *write* into another
  tenant either — `USING` alone would only hide rows on read.
- **`FORCE ROW LEVEL SECURITY`** so the table owner is not silently exempt.
  The bypass path is the role attribute, used explicitly by workers/migrations.

**Context binding.** `app/db/rls.py` sets the GUC with
`set_config(..., is_local => true)`, so it dies with the transaction: a pooled
connection cannot carry one request's tenant into the next. `tenant_scope()` is
a context manager that restores the *previous* value rather than assuming
empty, so nesting tighter does not widen on exit.
`resolve_organization` now calls `set_tenant` right after deciding the tenant —
the Python scope and the database scope can no longer drift apart.

**Tested (7):** policy list matches the mapped models (a new tenant table
cannot silently ship unpoliced) · without a tenant only platform rows are
visible · setting a tenant reveals exactly its rows · **a write into another
tenant is refused** (WITH CHECK) · nested `tenant_scope` restores the outer
tenant · the GUC is transaction-local across a commit · a malformed setting
does not fall open.

**Backend now 220 passed** (was 213), `ruff check .` clean. Live-verified
outside the suite: as the restricted role, no tenant ⇒ neither tenant's row;
tenant A ⇒ only A's.

### D-080 — CROSS-TENANT ATTACK TESTS FOUND A LIVE HOLE
The Phase 18 gate (`SYSTEM_ARCHITECTURE.md` §9) asks for cross-tenant attack
tests, so I wrote them **as attacks first**, expecting them to pass. Three
failed. That is the point of writing them as attacks rather than as
confirmations of the code I had just read.

**What was actually broken.** `content/repositories.get_node(db, node_id)`
filtered on `deleted_at` and nothing else. Every admin content page used it
with a raw uuid from the URL: `/admin/content/{node_id}`, `/edit`, `/publish`,
`/unpublish`, `/delete`. So a tenant-A admin holding *any* node uuid could
**read, edit, unpublish and delete a tenant-B node**. Phase 17's
`require_admin_permission` proved the admin had `content.manage` *somewhere*;
it never proved the target row was in that admin's tenant. Confirmed live:
the page returned **200 OK** with another school's node title.

**Fix, in two layers (both needed):**
1. `get_node(db, node_id, organization_id)` — a node is now visible only if it
   is platform content or belongs to the caller's org. `platform_only=True`
   exists for the one place that must act on platform content explicitly.
2. `RequestContext.organization_id` — carried so the *service* layer scopes
   too. Five `get_node` sites in `content/service.py` (update, status,
   delete, …) had the same hole; a router-only fix would have left the write
   path open. `getattr(ctx, "organization_id", None)` keeps callers that pass
   a bare object working.

**Attacks now tested (4 new):** a tenant admin cannot open another org's node
in the admin UI (303 out, and the title does not appear on the listing), cannot
edit it (the row is still unchanged afterwards), cannot unpublish or delete it,
and a student cannot read or complete another org's practice session by uuid
(404 both ways).

**Lesson recorded:** an authorization check on the *actor* is not an
authorization check on the *object*. `require_admin_permission` was correct and
useless here, and 17 passing isolation tests did not cover it because they all
went through endpoints that happened to scope by org already. Attack tests are
worth writing even when you are sure they will pass — especially then.

Backend 220 -> 224 passed, ruff clean.

### D-081 — THE SAME HOLE, THREE MORE TIMES
D-080 fixed `get_node`. Before moving on I swept every other repository getter
that takes a raw id from the URL, and wrote an attack for each. Three more
leaked:

| page | before fix | after |
|------|-----------|-------|
| `/admin/questions/{uuid}` | **200 + the statement text** | 303 out |
| `/admin/levels/{uuid}` | **200 + the level name** | 303 out |
| `/admin/orgs/{uuid}` | **200 + another school's name and member list** | 404 |

`get_question`, `get_level` and `get_organization` all filtered on the id
alone. The question one is the worst of the three: a question row carries
`answer`, so a foreign statement was not the only thing on the page.

The patterns are the same as D-080 and that is the finding: **this was a
missing convention, not three independent bugs.** Every "fetch by id" helper
defaulted to "no scoping" because the original single-tenant code had no
tenant to scope to. Adding `organization_id` to the first one and stopping
would have left the convention broken.

**A test that does not fail is not a test.** The question attack initially
passed against unfixed code — `_question()` in the fixture forgot
`organization_id=org`, so the row was *platform* content and every tenant was
entitled to it. I re-ran the three attacks with the scoping monkeypatched back
to the old behaviour and confirmed they turn 303/404 into 200. Worth doing
every time: an attack test that passes on the first run is a claim that needs
checking, not a result. (The `/admin/orgs` one returned 404 either way in that
run because `org_dep` already refuses the page; the assertion on the school
name is what makes it meaningful.)

**Fixed:** `get_question(db, id, organization_id)`,
`get_level(db, id, organization_id)`, and the org page now refuses to open any
org other than the acting one unless the caller is platform staff.

Backend 224 -> 227 passed, ruff clean.

### D-082 — SCOPING THE STUDENT PATH, AND A TEST THAT LIED TWICE
The admin surface is not the only place a uuid arrives from outside.
`POST /api/v1/progress/sessions` takes `level_id` straight from the client and
`start_session` looked it up unscoped, so a student could anchor a session on
another school's level and be served its questions.

**Two false passes before the real fix — both worth recording.**
1. The attack passed on the first run. Cause: my `_level()` fixture left
   `status="draft"`, so the 404 came from `status != "published"` and had
   nothing to do with tenancy. Fixed the fixture to published.
2. It passed again. Cause: `get_level`'s new `organization_id=None` default
   means **platform-only**, not "unscoped". So the 404 was real this time but
   for the wrong reason — and it also meant a student could no longer open
   **their own** level. Caught by checking the happy path, not just the attack.

That second one is the general trap: *a default that makes the attack pass
usually breaks the legitimate case too.* `None` cannot mean both "no tenant
context, show platform content" and "no filtering". So the default stays the
narrow platform-only reading, and callers that act on behalf of a tenant must
pass it explicitly.

**The discriminating check** — same student, two levels:
| level | result |
|-------|--------|
| own org | `409 no_questions` — found, then correctly refused for having no questions |
| another org | `404 not_found` — not found at all |

Different errors, same fixture, so the difference is the tenant filter and
nothing else. The test asserts `404` *and* `not "no_questions"`, because 409
would mean the foreign level was found.

**Threaded:** `start_session(..., ctx=None)` → `repo.get_level(db, id, ctx.organization_id)`,
passed from the router as `get_request_context(request)`; `complete_session`
uses `session.organization_id` (the session already knows its tenant);
admin level update/status/delete now scope through `ctx`. Level config
validation and the remaining badge/achievement admin writes still take raw ids
— recorded as open, see D-083.

Backend 227 -> 228 passed, ruff clean.

### D-083 — FINISHING THE SWEEP, PLUS A GUARD SO IT CANNOT REGRESS
Badge and achievement definitions have been per-tenant since D-068, but
`get_badge` / `get_achievement` still took a raw id, and four admin paths used
them that way: the badge page, the achievement page, and both delete paths.
Confirmed as leaks (monkeypatched back to the old lookup, both pages returned
**200** with another school's definition name), then scoped through `ctx` /
`request.state`.

**The real deliverable is the guard test.**
`test_every_tenant_scoped_getter_takes_an_organization_argument` walks the five
repository modules with `inspect` and fails if any getter for a tenant-owned
table lacks an `organization_id` parameter, or if a new `get_x(db, node_id)` /
`get_x(db, question_id)` appears in the old shape. Four consecutive decisions
found the same bug in six places; a fifth sweep would find a seventh. The
convention is now enforced by a test instead of by my memory.

**State of the sweep:** every raw-id read reachable from the admin UI and the
student API is scoped. Deliberately left alone:
- `get_level` calls inside unlock-rule *validation* (`_validate_unlock_rule`) —
  an admin composing a rule may legitimately reference platform levels; a
  scoped read here would reject valid configuration. Reviewed, not forgotten.
- `get_user_by_id` / `get_organization_by_slug` — neither takes a caller-
  supplied row id for a tenant-owned lookup; both are used for authentication
  or public routing where the tenant is not yet known.

Backend 228 -> 230 passed, ruff clean.

### D-084 — PARTIAL INDEXES, AND A CLAIM I HAD TO WITHDRAW
`DATABASE_SCHEMA.md` §11 names three hot slices that deserve partial indexes:
refresh tokens, published content, pending sync events. Migration `0012`.

**I was wrong about `sync_events`, and the drift check caught it.**
My first draft said the table had *no index at all*. It has two — migration
`0007` created `(user_id, status, received_at)` and `(user_id, seq)`. I had
grepped the models, not the migrations. What is actually missing is narrower
and more interesting: **both existing indexes lead with `user_id`, so neither
can serve the worker's global drain** ("next pending events, for anyone"). That
query was a sequential scan over a table that only ever grows.

**A real drift bug fell out of this.** Those two 0007 indexes were never
mirrored in the SQLAlchemy model, so `autogenerate` reported them as
`remove_index` on *every* run — the next person to trust autogenerate would
have silently dropped both. Now mirrored. The drift check went from 13 diffs to
11, and none of the remaining ones are mine (they are pre-existing
model-vs-DB shape differences: unique constraints declared as indexes, etc.).

**What is indexed now:**
| index | table | partial predicate | serves |
|-------|-------|------------------|--------|
| `ix_sync_events_pending` | sync_events | `status = 'received'` | worker drain, global |
| `ix_sessions_user_active` | practice_sessions | `status = 'in_progress'` | one-active-session lookup on every start |
| `ix_content_nodes_published` | content_nodes | `status='published' AND deleted_at IS NULL` | student browsing |
| `ix_refresh_tokens_active` | refresh_tokens | already existed (D-006) | asserted, not recreated |

**Tests (`tests/test_indexes.py`, 5):** each index exists, is partial, and has
the predicate the query needs — plus one that runs `EXPLAIN` and asserts the
planner actually picks `ix_sync_events_pending`. An index the planner never
chooses is decoration, and nothing else in the suite would notice it.

**Deliberately not done:** no EXPLAIN-based assertions on the other three (plan
choice depends on statistics that a test DB does not have), and no
`ANALYZE`/vacuum tuning — §11 says wait for real load, and there is none.

Backend 230 -> 235 passed, ruff clean.

### D-085 — SECURITY REVIEW: THE TABLE WAS AN INTENTION, NOT THE CODE
`SYSTEM_ARCHITECTURE.md` §8 lists CSP, HSTS, `X-Frame-Options`, `nosniff`,
`Referrer-Policy` as existing controls, and §8's last row asks for a threat
model + security review before production. I wrote the review against the
**running app** and the first check killed the table: `GET /healthz` returned
exactly `content-length, content-type, vary, x-request-id`. **No security
header of any kind, on any response.** The architecture document had been
describing a wish since Phase 2 and four phases of tests never noticed, because
nothing asserts on headers.

**Shipped (`app/core/security_headers.py`):** `nosniff`, `X-Frame-Options:
DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`,
`Cross-Origin-Opener-Policy`, and a CSP on HTML responses.

Three decisions inside that middleware that are the actual work:
1. **`script-src` has no `unsafe-inline`.** That is the XSS defence; without it
   the header is decoration. It is only possible because the templates use
   inline `<style>` blocks and **no inline `<script>`** — verified by grep
   before writing the policy, and pinned by a test that fails if someone adds
   `unsafe-inline` to `script-src` later.
2. **HSTS only when the request actually arrived over TLS.** Sending it from
   plain-HTTP localhost makes the browser force HTTPS on `localhost` for *every
   other project on that machine*. A test asserts the header is **absent** on
   plain HTTP, because "we forgot to send HSTS" and "we deliberately do not send
   HSTS here" look identical from the outside.
3. **No CSP on JSON.** It costs nothing and prevents the class of bug where a
   CSP breaks an API client for no security benefit.

**`SECURITY_REVIEW.md`**: 11 threats, each marked verified / found-and-fixed /
accepted / open — every "verified" line naming a test you can run or a command I
ran. Assets ranked, trust boundaries drawn, and a §4 listing what is
deliberately **not** built (payments, uploads, SSO) so nobody reads the §8 table
and assumes it.

**The finding I care most about is in §5 of that document**, not the code:
production must not connect as a `BYPASSRLS` superuser, or RLS is silently
absent while every test passes. That is exactly the false confidence D-079
recorded, now flagged where a deployer will hit it.

Backend 235 -> 241 passed, ruff clean. Verified live: 6 header tests, and
`grep` confirms zero `|safe` / zero `Markup(` on user data.

### D-086 — RESTORE REHEARSAL (A BACKUP NOBODY RESTORED IS A HOPE)
`SYSTEM_ARCHITECTURE.md` §10 puts a restore rehearsal in Phase 18/19 and names
`BACKUP_AND_RECOVERY.md`. There was a `pg_dump` line in the deployment plan and
no evidence anything had ever been restored — which is the state where people
discover, during an incident, that the dump has been failing since a schema
change or that the restore needs an extension the new box lacks.

**Actually rehearsed, on a real database** (`scripts/restore_rehearsal.sh`):
dump → `pg_restore` into a **fresh** database → verify. Result on a
fully-migrated database: restore `rc=0`, all five tables match the source row
counts, and the notice `RLS policies: 12, partial indexes: 3` — i.e. the
security controls travel **inside the dump**, they are not assumed to come back
from migrations.

**Why a fresh database and not "restore over the old one":** restoring over the
live DB hides dependency-ordering errors because the objects already exist. The
first thing a real incident does is restore somewhere else, so that is what the
script does.

**Why it asserts on RLS policies and indexes rather than just exiting 0:**
`pg_restore` is happy to produce a database that is *mostly* right. `D-079` is
worthless after a restore that silently dropped the policies, and nothing about
a successful `pg_restore` would tell you.

**Verified in the sandbox** end to end against a freshly migrated database
(`/tmp/rehearsal_pg`), output:
```
==> verifying
NOTICE:  RLS policies: 12, partial indexes: 3
==> comparing row counts
    organizations: 0   users: 0   content_nodes: 0   questions: 0   attempts: 0
OK: restore rehearsal passed
```
A seed row in the earlier manual run (99 KB dump) also proved data round-trips,
not just schema.

**Not claimed:** this is a rehearsal, not a backup schedule. The cron, offsite
copy and retention policy are deployment work (Phase 19) — this only proves the
dump/restore pair works and that the security controls survive it.

### D-087 — CLOSING MY OWN TOP OPEN ITEM IN CODE, NOT IN A DOC
`SECURITY_REVIEW.md` §5 item 1 said production must not connect as a
`BYPASSRLS` superuser "or RLS is silently absent while every test passes". A
document is not a control — nobody reads §5 at 2am during a deploy, and the
failure mode is invisible (everything works, the net is simply not there).

So the check moved into startup: `app.db.rls.assert_rls_is_effective` queries
`pg_policies` and `pg_roles`, and `create_app()` calls it **in production
only**. It refuses to boot when either
* no `tenant_isolation` policies exist (migration 0011 was skipped), or
* the connected role is `rolsuper` or `rolbypassrls`.

Deliberate shape of the check:
* **Production-only.** Tests and local dev connect as `postgres`; failing there
  would make the guard unshippable and it would be deleted within a week.
* **Not `rolbypassrls` alone.** A staging box may legitimately run as the
  table owner, which `FORCE ROW LEVEL SECURITY` already handles. Checking both
  the policy count and the role exemption tests what actually makes the net
  work, rather than one proxy for it.
* **The error names the fix** and points at the review section.

**Tests (2):** the guard raises against the superuser connection (which is what
the test DB already is — the bad configuration needs no simulation), and
passes against the restricted `mathtricks_app` role.

This is the difference worth keeping: §5 was a *recommendation*; this is a
deployment that fails loudly. Backend 241 -> 243 passed, ruff clean.

## PHASE 19 — DEPLOYMENT & OPERATIONS

### D-088 — CI: THE GATE THAT REPLACES "I REMEMBERED TO RUN IT"
`TESTING_GUIDE.md` has said "CI (Phase 19 wiring): ruff → pytest → alembic
upgrade on scratch Postgres → build" since Phase 3. There was no `.github/`
directory at all. Every one of the 243 backend tests and 85 app tests in this
project has been run by a human who remembered to run it — including D-077,
where the app shipped a compile error nobody caught because **no test
constructs `MathTricksApp` and no CI compiles it**.

Three jobs, in the order that wastes the least time:

**`backend.yml`**
* `lint` — pinned `ruff==0.17.6`, runs in seconds, fails before we spend minutes
  on Postgres.
* `test` — a real `postgres:18` service, with `TEST_DATABASE_URL` set so
  `conftest.py` takes its **CI/real-deployment** branch instead of the embedded
  `pgserver`. That matters: the embedded server is a convenience for a sandbox,
  and a test suite that only ever runs against it never exercises the
  connection path production uses.
* `migrations` — separate from `test` on purpose. "The tests pass" and "a fresh
  database can actually be built" are different claims, and only the second one
  protects a deploy. It does a **full `downgrade base` → `upgrade head`**
  round trip, not a single step, then asserts `tenant_isolation` policies = 12.
  A downgrade nobody ever ran is a downgrade that does not work, discovered at
  the worst possible moment.

**`app.yml`** — Flutter `3.50.2` pinned **exactly** (not `stable`: an unpinned
SDK turns a green build red on a Tuesday for reasons unrelated to the commit),
then `pub get` → `build_runner` → `analyze` → `test`. `build_runner` runs first
because `app_database.g.dart` is **not committed** (verified), so analyze
without it reports missing-part errors that have nothing to do with the diff.

**Verified locally before committing:** the YAML parses; and the claim the
`migrations` job makes is true — I ran `downgrade base` → `upgrade head` against
the sandbox DB and got back 38 tables and 12 policies.

**Honest limitation:** this sandbox cannot execute GitHub Actions, so the
workflows themselves are unproven until the first run. What I verified is the
content of each step, not that GitHub runs them. If a job fails on first run the
fix belongs in the workflow, not in a deleted job.

### D-089 — PRODUCTION STACK, AND D-087'S OPEN ITEM ACTUALLY CLOSED
`docker-compose.yml` was a development file: `--reload`, bind-mounted source,
Postgres and Redis published on the host, and the app connecting as
`mathtricks` — which is the **owner** of every table. D-087 said production must
not connect as a role RLS is bypassed for; that was a recommendation. This makes
it real.

**`docker-compose.prod.yml`** differences, each one a specific failure:
| change | what it prevents |
|--------|------------------|
| no `--reload`, image-shipped code | the running code being whatever is on disk |
| Postgres/Redis on an `internal` network | the most common way a small deploy is owned |
| `read_only: true`, `no-new-privileges` | the API writing to its own filesystem |
| `migrate` as a one-shot job | every worker racing to migrate on deploy |
| no `DOCS_ENABLED` | an admin API with a public Swagger page |

**The important part is the role split.** `scripts/init-db.sql` creates
`mathtricks_app` as `NOSUPERUSER NOCREATEROLE NOINHERIT NOBYPASSRLS` and the
API connects as it. `scripts/grant-app-role.sql` grants row access only — no
`CREATE`, no `ALTER`, no `DROP` — then **verifies its own claim** and raises if
the role is superuser, bypasses RLS, or the 12 policies are missing.

**Run for real, not read.** Against a freshly created database:
```
NOTICE:  app role OK: superuser=f, bypassrls=f, policies=12
mathtricks_app|f|f|f        -- rolsuper, rolbypassrls, rolcreaterole
ERROR:  permission denied for schema public     -- DDL attempt, correctly refused
 count 0                                         -- row reads still work
```
So the app can read and write rows and cannot reshape the schema, and the 12
`tenant_isolation` policies apply to it. That is D-087 §5 item 1 closed with
evidence instead of a note.

Also fixed a bug in my own verification path: the first `grant-app-role.sql` run
failed with "no policies" because I had migrated a throwaway database that was
gone by the next command — every Python process in this sandbox boots its own
`pgserver`. Re-ran against the persistent instance and got 12.

### D-090 — PRODUCTION NGINX: THE EDGE HALF OF THE POSTURE
`nginx/dev.conf` proxies everything with no TLS, no limits, no size cap.
`nginx/prod.conf` + `proxy_common.conf`:
* TLS 1.2 floor (1.0/1.1 are dead), **HSTS one year without `preload`** —
  preload is effectively irreversible for a domain and should not happen on day
  one.
* `X-Forwarded-Proto` set properly, which the app reads to decide whether to
  send HSTS (D-085) and to build absolute URLs in password-reset emails. Getting
  this wrong produces reset links pointing at `http://`, which is the kind of
  bug that only shows up in production.
* **Separate rate-limit zones for auth (`5r/m`) and general (`20r/s`).** One
  shared zone means a burst of legitimate browsing locks people out of login,
  and the resulting ticket looks like a bug in the login code. `burst=10 nodelay`
  lets a human fix a typo while throttling a script.
* ACME challenge stays reachable on HTTP; everything else is a 301.

**`tests/test_deployment_posture.py` (12)** pins all of it — including two
things that look like pedantry and are not:
* The nginx HTTP block must **not** carry HSTS (same rule as D-085, one layer
  out).
* `preload` must not appear in the TLS directives.

**Two of those tests were wrong when written, and I only found out by trying to
break them.** The port test string-split on the first occurrence of `postgres:`,
which matches inside `image: postgres:18` — so it passed with
`ports: ["5432:5432"]` sitting in the file. It parses YAML now, and
re-introducing the published port makes it fail. The other one asserted on raw
text, so a comment *explaining* that `--reload` is deliberately absent counted
as a violation. Comments are stripped now.

A test that has never failed is a test that has never been verified. These were
checked by reintroducing the exact regressions they exist to catch.

Backend 243 -> 255 passed, ruff clean.

### D-091 — BACKUPS: THE SCRIPT, AND THE BUG RUNNING IT FOUND
`SYSTEM_ARCHITECTURE.md` §10 has said "nightly `pg_dump` + offsite copy" since
Phase 1 and named `BACKUP_AND_RECOVERY.md`, which did not exist. D-086 proved a
dump *can* be restored; nothing produced dumps.

**`scripts/backup.sh`**, and the reasons behind the boring bits:
* **Writes to `*.dump.partial`, renames only after `pg_restore --list`
  succeeds.** This is the bug the script found in itself on its third run:
  `pg_dump` creates its output file *before* connecting, so dumping a
  non-existent database left an **empty `.dump`** behind. An empty file matching
  the rotation glob is exactly how "we keep 14 days of backups" becomes 14 empty
  files nobody noticed. Verified: failure now leaves 0 files, success leaves 1.
* **Warns when the dump is less than half the previous one.** A database that
  lost its data still dumps successfully.
* **Retention by count, not `find -mtime +7`.** Date arithmetic deletes things
  you did not expect when the clock or run frequency changes. Verified: 5 runs
  with retention 3 left exactly 3 files.
* **Says "LOCAL ONLY" out loud when `BACKUP_REMOTE` is unset.** A backup on the
  same disk as the database is a second copy of the same failure, and silence is
  how people assume it is configured.

**`BACKUP_AND_RECOVERY.md`** documents what is in the backup and — more
usefully — what is not (Redis by design, uploads because they do not exist yet),
the incident procedure (stop writes, rename the broken DB rather than dropping
it, restore into a new database), and the numbers to quote to customers
(24h RPO, not "continuous").

**A claim in that document I did not want to guess at:** step 3 says the grant
script must be re-run after a restore. Verified rather than assumed — after
`pg_restore --no-privileges`, the app role gets `permission denied for table
organizations`; after `grant-app-role.sql` the same query returns a row count
and prints `app role OK: superuser=f, bypassrls=f, policies=12`.

**§7 lists what is still missing**, and the first item is the one that matters:
no automated restore verification. The rehearsal is a script a human runs. A
nightly run against the latest dump would turn a ritual into a guarantee.

### D-092 — DEPLOYMENT RUNBOOK, WITH VERIFIED AND UNVERIFIED MARKED
`SYSTEM_ARCHITECTURE.md` §13 lists "Provider-specific deployment runbook (Phase
19)" as out of scope until now. `DEPLOYMENT.md` closes it.

**The document's main feature is that it distinguishes what I ran from what I
could not.** Every step is marked ✅ (executed in the sandbox, output quoted) or
⚠️ (no Docker daemon / no public DNS / no CA — written from the repo config,
first run is the real test). An appendix table lists each claim with its method.
A runbook that presents nine verified steps and four guesses as thirteen
identical steps is worse than no runbook, because the operator cannot tell which
failure is theirs.

Verified claims behind it:
* migration round trip — `downgrade base` → `upgrade head`, 38 tables, 12 policies.
* app role — `rolsuper=f rolbypassrls=f`, DDL refused, row reads work.
* grant script — prints `app role OK: superuser=f, bypassrls=f, policies=12`.
* restore rehearsal — fresh DB, 12 policies, 3 indexes, matched counts.
* backup failure leaves **0** files; rotation keeps exactly N.
* `/readyz` shape — and this one is worth a note, see below.

**A live finding while writing step 7.** The sandbox has no Redis, so
`/readyz` currently returns **503** `{"database":"ok","redis":"error"}`. That is
the endpoint behaving correctly, and it is exactly what an operator will see on
a half-broken deploy — so the runbook says to watch `/readyz`, not `/healthz`,
and a new test pins the contract: the status code must agree with the
per-dependency map, and `/healthz` must stay dependency-free (a Redis blip must
not make Docker restart a healthy API).

**Configuration that fails silently gets its own table**, because those are the
ones that survive a deploy: `DATABASE_URL` pointing at the owner means the app
works perfectly with no tenant isolation. Everything else on that list fails
visibly; that one does not.

`.env.example` gained a production section for the two Phase 19 innovations
(`POSTGRES_OWNER_PASSWORD`, `BACKUP_*`), each with the reason it exists.

Backend 255 -> 261 passed, ruff clean.

### D-093 — VENDORED ASSETS, AND A CSP THAT CAN FINALLY BE STRICT
`D-010` pinned `cdn.jsdelivr.net` URLs for Tailwind, htmx and Alpine, with
"self-host in Phase 19" attached since Phase 5. Done.

**The interesting part is what it unlocked.** `D-085` had to write
`script-src 'self' https://cdn.jsdelivr.net 'unsafe-eval'` — that is a CSP that
permits the two things an XSS payload most wants: a third-party origin that
could serve anything, and `eval`. It was the best available then. Now:

```
script-src 'self'
```

No third-party origin, no `unsafe-eval`, no inline. This took checking an
assumption rather than believing it: Tailwind's browser build was *assumed* to
need `unsafe-eval`, and the vendored `tailwind-browser-4.3.5.js` contains
**zero** occurrences of `eval(` or `new Function` — counted, not assumed.

**Files** (unmodified upstream npm artifacts, SHA-256 recorded):
htmx 2.0.11 (52 KB), Alpine 3.17.6 (56 KB), Tailwind browser 4.3.5 (287 KB).
`VENDOR.md` documents provenance, the exact tarball URLs, an update procedure,
and — importantly — the **known limitation**: Tailwind's runtime build generates
CSS in the browser, which is why `style-src` still needs `'unsafe-inline'`. A
build step is the correct fix and it changes the asset pipeline for every
template, so it is recorded rather than done under cover of a vendoring commit.

**`.dockerignore` added.** There was none, so `COPY . .` was shipping `tests/`,
`__pycache__`, `.ruff_cache` and `requirements-dev.txt` into the production
image. Tests are not merely bloat there: the fixtures create users and
organizations, and they would be readable inside the running container. Verified
that app code, the vendored assets and migrations survive while tests and caches
do not.

**Tests (7, `tests/test_static_assets.py`):** each file exists and is not a
stub (size floor + a marker string, because a 0-byte or error-page asset is
served with a perfectly happy 200) · no template references a third-party CDN ·
the CSP has neither a CDN nor `unsafe-eval` and `script-src` is exactly
`'self'` · the `/static` mount actually serves the files · `nosniff` reaches
them.

Backend 261 -> 268 passed, ruff clean.

### D-094 — A STORED XSS IN THE CMS, AND A CSP CHANGE THAT WOULD HAVE BROKEN THE SITE
Two things found by *checking* the previous decision instead of trusting it.

**1. Stored XSS in CMS markdown (severity: high, public surface).**
`D-093` tightened the CSP and I went looking for `|safe` to confirm the "no
unsafe rendering" claim I had written in `SECURITY_REVIEW.md` §T4. There are
three (`body_html`, `jsonld`, `jsonld_extra`). `jsonld` escapes `</`; `body_html`
comes from `render_markdown`, whose docstring says raw HTML is escaped — which
is true, and was not enough.

Markdown's *own* link syntax produces a real `<a href>`, and `markdown` does not
vet the scheme:

| payload | before |
|---------|--------|
| `[x](javascript:alert(1))` | `<a href="javascript:alert(1)">` |
| `[x](JaVaScRiPt:...)` | executed |
| `[x](java\tscript:...)` | executed (browsers strip control chars) |
| `[x](data:text/html;base64,...)` | executed |
| `[x](vbscript:...)` | executed |
| `![x](javascript:alert(1))` | `<img src="javascript:...">` |

That is a stored XSS on the anonymous marketing site, delivered by a CMS body.
Found by feeding payloads to the function rather than reading it — six of seven
executed despite the code looking safe.

**Fixed:** normalise the URL (strip `\x00-\x20\x7f`, lowercase — because
`java\tscript:` is a valid scheme prefix to a browser), reject
`javascript:/vbscript:/data:/file:/blob:`, and apply it to **both `href` and
`src`**. The image vector was found by a second round after the first fix: my
regex matched `<a ... href` only, and `![x](javascript:...)` sailed through.
Rewrites to `#` rather than removing the element so the text survives.

**2. My own CSP change would have broken the FAQ accordion.**
`D-093` removed `'unsafe-eval'`. Then, checking the vendored Alpine file:
**one `new Function`** — Alpine's expression evaluator. With
`script-src 'self'` that throws, and the failure is silent to everyone except a
visitor who clicks the accordion. Replaced with `@alpinejs/csp@3.17.6`, the
build Alpine publishes for this exact constraint (zero `eval`/`new Function`),
and removed the dead Alpine tag from the admin base template, which loaded
55 KB for zero `x-data` attributes.

Both are the same lesson as `D-081`: the claim "assets are vendored and the CSP
is strict" was true, and the system was still broken. Grep the artifact, not the
package name.

**Tests: 25** (`tests/test_markdown_safety.py`) — 9 dangerous payloads × 2
(neutralised, text preserved), 5 legitimate links that must keep working, raw
HTML still escaped, excerpt has no markup. Reverting the sanitiser fails 7 of
them. Plus **1** in `test_static_assets.py` asserting the Alpine file contains no
`new Function`, so the wrong build cannot come back.

One test in this suite was itself wrong and got fixed: `"onerror=" not in html`
fails on *correctly escaped* output, because the escaped text contains the
string. It asserts on tags now.

Backend 268 -> 294 passed, ruff clean.

### D-095 — PHASE 19 CLOSED: WHAT SHIPPED, AND WHAT STILL NEEDS A HUMAN
Phase 19 is "deployment and operations". `SYSTEM_ARCHITECTURE.md` named four
things: CI, backups with offsite copy, a provider runbook, and self-hosted
frontend assets. All four exist now. Two of them found bugs while being built.

**Backend: 294 passed** (was 243 at the end of Phase 18), `ruff check .` clean,
25 test files. No Flutter changes in this phase, so the app stands at 85 tests as
last verified on the user's machine — not re-run here.

| Item | Artifact | Verified |
|------|----------|----------|
| CI | `.github/workflows/{backend,app}.yml` | YAML parses; each step's content checked; Actions itself not executed here |
| Production stack | `docker-compose.prod.yml` | posture tests; no Docker daemon here |
| App role split | `scripts/{init-db,grant-app-role}.sql` | run: `superuser=f bypassrls=f policies=12`, DDL refused |
| Edge | `nginx/prod.conf`, `proxy_common.conf` | brace/directive check; no nginx binary here |
| Backups | `scripts/backup.sh` | run: success, failure (0 files), rotation |
| Restore | `scripts/restore_rehearsal.sh` | run end to end (D-086) |
| Runbook | `DEPLOYMENT.md` | ✅/⚠️ marked per step, appendix of methods |
| Vendored assets | `app/static/vendor/` | served, hashed, CSP `script-src 'self'` |

**Bugs this phase found**, all in code that already passed its own tests:
* `backup.sh` left an empty `.dump` on failure — "14 days of backups" could be
  14 empty files (D-091).
* The app would have shipped with **zero security headers** had I not checked
  the running app against the architecture table (D-085, Phase 18, but the same
  habit).
* CMS markdown allowed `javascript:` links — stored XSS on the public site (D-094).
* My own CSP tightening would have broken the FAQ accordion, because the
  vendored Alpine build uses `new Function` (D-094).
* `.dockerignore` did not exist, so tests and fixtures shipped in the image (D-093).
* Two of my own posture tests passed against broken config; both fixed and
  mutation-checked (D-090).

**What still needs a human before real users.** These are not code tasks and no
amount of further work in this sandbox can close them:
1. **First CI run.** The workflows have never executed. The first push will
   find whatever is wrong with them.
2. **First `docker compose -f docker-compose.prod.yml up --build`.** No Docker
   daemon here; image builds are unproven.
3. **TLS issuance** and a real domain.
4. **A timed restore drill** on production-sized data — the rehearsal proves
   correctness, not speed. `BACKUP_AND_RECOVERY.md` §7 says so.
5. **An external security review.** `SECURITY_REVIEW.md` is a self-review and
   should not be treated as one; it found six real defects, which is an argument
   for how much a hostile reader would still find.
6. **Monitoring/alerting.** Sentry is wired; nothing pages anyone.

The honest summary of Phase 19: everything a repository can own is done and
tested; everything that needs a machine this sandbox does not have is written
down, marked, and waiting.

### D-096 — AN INVITE TOKEN COULD JOIN THE WRONG ORGANIZATION
First slice after Phase 19: the same treatment for the auth surface that Phase
18 gave the tenant surface — write attacks, not confirmations. The first one
landed.

**The bug.** `accept_invite` validated the token, then asked "which org is this
user invited to?" via `_member_awaiting_invite`, which returns the **most
recent** pending membership. `auth_tokens` carried no organization at all, so
the token was never consulted about what it was inviting someone to. With two
live invitations (A older, B newer):

```
token for org A  ->  joined org B
```

Reproduced end to end through `invite_member` (token pulled out of the queued
email, exactly as a user would get it). Consequences beyond confusion: A's token
is **consumed**, so the seat the admin created is spent, and A's admin now has a
roster row for someone who is not in their org. With three invitations it is a
coin toss. It is also a plausible escalation primitive — control the newer
invite and the victim's acceptance of the older one settles them somewhere they
did not agree to.

**Why Phase 18's attack suites missed it.** They answer *isolation* — can tenant
A read tenant B's rows. This is *authenticity* — does this token mean what it
says. Both are "security on a uuid from outside", and only one of them had
tests. Worth remembering: I wrote 27 isolation attacks and zero authenticity
attacks.

**Fix.** Migration `0013` adds `auth_tokens.organization_id`, backfilled only
where **exactly one** pending membership exists for that user (guessing is how
the original bug happened). `invite_member` writes it; `accept_invite` reads it
and looks up that membership specifically. The old "most recent" path survives
only for tokens minted before the column, i.e. NULL.

**The guard test from D-083 immediately caught my own change.** Adding an
`organization_id` to `auth_tokens` made `tenant_tables()` report it, and
`test_policy_list_matches_the_models` failed — a table with a tenant column and
no RLS policy. The right answer is *not* a policy: invite tokens are looked up
before the caller is authenticated, so there is no tenant GUC to bind, and the
token hash is the capability. `RLS_EXEMPT` now records that with a reason, and
the test still fails for a genuinely new table.

**Tests: 4** (`tests/test_invite_binding.py`) — token joins the org it was
issued for (the regression) · two invitations are two independent seats · a
consumed token cannot be replayed · someone else's token is refused **and not
consumed**, so the real invitee can still use it. Reverting the fix fails the
first one.

Also adjusted: `test_invites::test_token_is_single_use` now accepts either
failure message, because the check order changed — the token is found and valid
while the *membership* is gone. The refusal is what matters, not the wording.

Backend 294 -> 298 passed, ruff clean.

### D-097 — "ATOMICALLY SINGLE-USE" WAS A READ-THEN-WRITE
`consume_auth_token`'s docstring said *"Atomically single-use: returns False if
already consumed."* The body was:

```python
if token.used_at is not None:   # read
    return False
token.used_at = _now()          # write
return True
```

That is not atomic, and nothing about reading it makes that obvious — the
comment says atomic and the code is a two-step. Reproduced with two threads and
one invite token:

```
RACE results: [('ok', '<org>'), ('ok', '<org>')]
RACE accepted count: 2   (1 expected)
```

Both accepted. So a single-use invite was spent twice, an audit entry recorded
one use, and the "single-use" guarantee applied to sequential requests only —
which is not the case an attacker exercises.

**Fixed:** the guard and the write became one statement.

```sql
UPDATE auth_tokens SET used_at = now()
 WHERE id = :id AND used_at IS NULL AND expires_at > now()
```
The second session blocks on the row lock, re-evaluates the predicate after the
first commits, and updates **zero rows**, which is what the caller is told. The
Python pre-check stays only to skip a pointless round trip. Verified: same
two-thread probe now returns `[('ok', ...), ('err', AppError)]`.

**This affects every single-use token in the system**, not just invites:
password reset, email verification, and MFA setup all call this function. A
doubled password-reset consumption is not an escalation on its own, but it is
the same class of defect and it was in one place, so one fix covers them.

**The pattern worth keeping:** the two bugs this slice found (D-096, D-097) were
both invisible to reading and both found by *doing the wrong thing on purpose* —
accepting a token that belonged to another org, and firing one token twice at
once. 300 tests passed before and after; only the new ones distinguish.

**Tests: 2** — parallel consumption succeeds exactly once · a *refused* attempt
leaves the token usable (the atomic path must not burn it). Reverting the fix
fails the first.

Backend 298 -> 300 passed, ruff clean.

### D-098 — LOGIN LIMITER: ONE OF TWO PROBLEMS FIXED, AND SAYING WHICH
The limiter counted hits per IP and nothing else:

```python
key = f"rl:{bucket}:{ip}"
```

Two different problems hide behind that line, and it matters that they are
separate because only one is fixable here.

**Fixed — the botnet bypass.** A distributed attempt (one address per request)
never tripped any key, so the only defence against credential stuffing was that
the attacker had to be polite. Now the same call also counts against the
account being acted on, so the budget follows the target, not the source.

**Fixed — the shared-address lockout.** Five wrong passwords from a school, an
office or a NAT used to lock out *everyone* behind it, because the per-IP budget
is what the tight limit was attached to. The tight limit is per account now and
the IP keeps a loose backstop, so a noisy neighbour cannot spend a stranger's
budget.

**Not fixed — the lockout weapon.** One attacker address can still spend the
victim's account budget and keep them out for the window. I verified this after
the fix: locked out at 5–6 wrong attempts, correct password returns 429. It is
inherent to any account-keyed throttle. The answers are an unlock link by
verified email or a CAPTCHA after N failures, both of which are product
decisions with email-flow implications — so they are recorded in
`SECURITY_REVIEW.md` §5 item 0 instead of improvised at the end of a slice.

**This is the part worth keeping.** My first version of the slice claimed the
lockout was fixed. Reverting the fix failed only *one* of the four new tests,
which is what exposed the overclaim: three of them passed under the old code, so
they were not testing what I thought. The docstring in
`tests/test_login_lockout.py` now states plainly which half is fixed, and the
"not fixed" note sits next to the test that would prove it if it ever is.

Backend 300 -> 305 passed, ruff clean.

### D-099 — SAME RACE, ONE FUNCTION OVER: REFRESH ROTATION
After D-097 I asked the obvious follow-up: *where else does a guard-free claim
live?* `consume_refresh_token` was the next one —

```python
def consume_refresh_token(db, token) -> None:
    token.used_at = _now()      # no guard at all
    token.revoked_at = _now()
```

and `service.refresh` checked `used_at` in Python before calling it. Two
barrier-synchronised DB sessions on one refresh token:

```
RR2 results: ['ok', 'ok']    (1 expected)
```

Both got a fresh token pair. So one stolen refresh token silently became **two
independent live sessions**, and rotation — the thing that makes reuse detection
meaningful — was not happening. Same class as D-097; this one is worse because
refresh tokens are the long-lived credential.

**Fixed** to a conditional UPDATE returning a row count. The loser of the race
now also revokes the family and is told 401, which is the correct answer for a
replayed refresh token.

**A process note worth keeping.** My first attempt to prove the fix did
something was to revert the function and re-run the test. It passed — which
looked like the test was useless. It was not: my revert script used a regex that
silently matched nothing, so I was tested the *fixed* code against itself twice.
The check that actually works is to write the old body out explicitly and diff
it, then re-run. Second attempt:

```
--- WITHOUT fix ---  1 failed
--- WITH fix ---     1 passed
```

I nearly reported "the test does not discriminate" about a test that
discriminates perfectly. The lesson is not "trust the tests"; it is **verify
that the revert you did is the revert you think you did** — the same class of
mistake as trusting a green suite that never exercised the code.

**Checked and already safe:** ledger double-credit (`uq_xp_ledger_event` /
`uq_coin_ledger_event` unique constraints) · sync ingest (`IntegrityError`
handling) · email outbox (`FOR UPDATE SKIP LOCKED`). Not every guard-free write
is a bug; most are covered by a constraint, which is the better place for it.

Backend 305 -> 306 passed, ruff clean.

---

## D-101 — An MFA code is a one-time password (Phase 21)

**Found by an attack, not by reading code.** Phase 20 left a list of leads; the
first one ("admin login/MFA challenge replay") was written down as a suspicion.
Turning it into an HTTP request took four minutes and it worked on the first
try:

```
TOTP code: 943874
admin login: 200 mfa_required: True
challenge #1 (legit):                200  session family issued: True
challenge #2 (SAME code replayed):   200  session family issued: True
replayed session can call /auth/me:  200
```

The same six digits, with the same `mfa_token`, minted a second *independent*
session family. Not a reuse of the first session — a fresh one, which the
replayed holder then owns.

**Why the hole existed.** Both entry points asked the only question they knew
to ask:

```python
if not pyotp.TOTP(secret).verify(code, valid_window=1):
    raise AppError(401, ...)
```

That is "is this code correct", and the answer stays yes for about 90 seconds
(the step plus a neighbour either side). Nothing anywhere recorded that a given
code had been *spent*, and the `mfa_pending` token lives 5 minutes, so the
window for replay was the whole of it. A one-time password that can be used
more than once is a password.

The attack this enables is boring rather than exotic: shoulder-surf the code,
or read it with a browser extension, or relay it through a phishing proxy and
keep a copy. MFA's promise is that a stolen code is worthless once used. Here
it was worth a session, and could be used again.

**Fixed** with `mfa_used_steps`, primary key `(user_id, step)`. Claiming a step
is an `INSERT` that can only succeed once, so the database — not the process —
decides. That mattered: an in-memory set would have been a one-line fix and
wrong the moment the app runs more than one worker, which it does in
production. Same shape as D-097/D-099, deliberately: a security claim should
live somewhere that survives being wrong about the deployment.

Which step a code belongs to is identified before spending it (`totp.at(...)`
over the same three steps `valid_window=1` allows), because spending the
*current* step when the caller sent the *previous* one would leave the current
step free and would reject a perfectly legitimate login a step later.

**Both entry points go through one module** (`app/modules/auth/mfa.py`):
`/api/v1/auth/admin/mfa/challenge` and the admin website login
(`admin/sessions.verify_mfa_and_issue`). Two copies of a security check is how
one of them gets forgotten; the phase that finds a bug in copy A usually finds
it still in copy B six months later.

**A fix that would have passed its own test and done nothing.** The admin
website route never commits its request session — `issue_admin_session` opens
its own. Putting the claim on the caller's session therefore rolled it back on
close: replay stayed possible in the code that "fixed" it. Caught by reverting
the commit and watching the website test fail on its own:

```
--- claim removed entirely ---      4 failed  (API + web + row + shared-guard)
--- commit removed, claim kept ---  1 failed  (shared-guard/web test only)
--- both restored ---               0 failed
```

The middle line is the useful one. It says the `db.commit()` is load-bearing,
and that the test notices the difference between "the code looks right" and
"the code works". 7 tests added; backend 306 → 313 passed, ruff clean.

**Not fixed here, deliberately:** the MFA *setup/enable/disable* codes use the
same `valid_window=1` check with no single-use rule. Replaying one of those
re-runs an operation the account owner already performed on themselves, so the
impact is a repeated no-op rather than a new session — recorded in
SECURITY_REVIEW §5 instead of bundled in, because mixing "grants a session" and
"confirms a setting" in one change makes both harder to review.

---

## D-102 — The invite page's generic message was honest; its clock was not (Phase 21)

**Second attack of the phase, second lead from the Phase 20 list.** The invite
landing page (`/invite`) asks for the invitee's email and password on the page
itself, and its docstring states the constraint plainly:

> Deliberately generic failure text: this page must not become an
> account-existence oracle for a token someone else's mail carried.

The text is generic. The status code is generic. The HTML is byte-identical.
So the comment was true and the protection was absent anyway:

```
REAL  account, wrong password:  median 113.12 ms
GHOST account, same password:   median   8.83 ms
DELTA = 104.29 ms   RATIO = 12.8x
```

Argon2 only runs when there is a hash to verify. An address with no account
skips the expensive step entirely and answers in template-render time. One
request per candidate sorts a list of addresses into "has an account" and "does
not" — and no valid invitation token is needed, because the password check runs
before the token is consulted (`test_a_wrong_invite_token_does_not_leak_the_account_either`
pins this).

**Fixed** with the equaliser that already exists for exactly this reason:
`auth_service._timing_dummy_verify`. Login and admin login both
call it on an unknown address; this page was the one credential path that had
the comment and not the call. After: median 154 ms vs 134 ms, ratio 1.1x.

**The lesson is about a class of bug, not this page.** "Generic error message"
is the standard mitigation for enumeration and it only addresses the *response*.
Every place that branches on existence still has to make the *work* the same.
The cheapest way to audit that is to grep for the message and check each site
actually reaches the equaliser — which is how this was found, by reading the
comment and looking for the line that should have followed it.

**Where else the question was asked and answered "no":** `forgot-password`,
`resend-verification`, `login`, `register`, and `admin/login` all equalise (the
first four were verified byte-identical and timing-equal in Phase 20; the last
uses its own dummy hash). No other branch-on-existence path without an equaliser
was found by grepping the auth surface.

3 tests added. Backend 313 → 316 passed, ruff clean.

---

## D-103 — The invitation page must describe the invitation it accepts (Phase 21)

**Third defect, and the first one found by re-reading my own earlier fix.** D-096
established that an invite token is authoritative about its organization:
`accept_invite` resolves the membership through
`_member_for_invite(row.user_id, row.organization_id)`. The phase added a
migration, a column, `RLS_EXEMPT` reasoning and six tests — and changed one of
the two places that resolve this membership. The landing page kept calling
`_member_awaiting_invite`, the "most recent pending" lookup that D-096 had just
declared wrong.

With two live invitations (org A as teacher, then org B as student):

```
token A headline -> org='Org-D0Aa5224B4' role='student'   (that is org B)
token A SHOULD show: Org-09Daeaa3D5 / teacher
accept(token A) actually joined: org A, role 'teacher'
```

The page said **"Join Org B as a student."** The person typed their password
into that page. They became a **teacher in Org A**. This is a consent failure
and the role direction makes it an understatement: the page promised *less*
access than was granted, in a *different* organization. D-096 fixed the join and
left the sentence describing the join wrong, so the fix made the product safer
and the UI more misleading at the same time.

**Fixed** by using the same lookup on both paths. The test asserts the
invariant directly — *the page never disagrees with what accepting does* — rather
than re-listing the expected org and role. That phrasing is the point: D-096
tested only the half it changed, which is exactly why the other half drifted.

**The reusable lesson (now the second time this phase).** A fix is not "the
code that computes X is corrected"; it is "every caller of X agrees". D-101 had
the same shape in miniature — two MFA entry points, one fixed and one forgotten
until both were routed through a single module. When a phase changes *meaning*
(scoping a token to an org, making a code single-use), the audit is over
**readers**, not over the function that was edited. Grep the old helper's name
after replacing it; if it still has callers, the phase is not done.

4 of 5 tests fail when the old lookup is restored to `invite_headline` only.
5 tests added. Backend 316 → 321 passed, ruff clean.

---

## D-104 — A password reset must spend every outstanding reset link (Phase 22)

**The defect, and why it is the worst of the five found so far.** Requesting a
reset mints a new token and leaves earlier ones live for their full hour — that
part is right, a double-click should not break the first email. What was missing
was the other end: completing a reset spent *one* token.

```
forgot #1 -> token1        (attacker has mailbox access, or took the link)
forgot #2 -> token2        (victim notices, requests a reset, uses it)
reset with token2: 200     -> victim's password is New-Pass-1
ATTACKER's older token1 used AFTER that: 200
  -> attacker password now works: 200
  -> victim's password still works: 401
```

The recovery did not recover. The attacker set a third password with a link
they already held and put the victim back out of their own account — while the
victim believed the incident was closed. Every other defect this project has
found costs an attacker time or a session; this one makes the *remedy* the
attack, and it silently undoes the one action a user is told to take after a
compromise.

**Fixed** by spending every unconsumed `password_reset` token for that user, in
the same transaction as the password change
(`repo.consume_auth_tokens_for_purpose`). Deliberately **not** fixed by
invalidating older links at mint time: that punishes the ordinary two-emails
case to defend a case the completion path can defend properly.

**Four neighbours probed and found correct** — this phase's value is partly
knowing what *not* to change:

1. **`logout-all` reaches everything.** Three API sessions: all three 401 after,
   refresh also 401. And it reaches the separate admin-web system: the cookie
   session drops to 303 and can no longer write. The two credential systems
   share `refresh_tokens`, so a single `revoke_all_for_user` covers both.
2. **A password reset invalidates the admin website cookie** too — same
   mechanism, verified by attempting an admin write after the reset.
3. **MFA survives a reset.** An admin with TOTP enabled: the reset succeeds, the
   secret is untouched, and the next admin login answers `mfa_required: True`
   with no access token. Recovery is not a path around the second factor.
4. **Existing single-use rules hold**: expired reset token → 400 (from the SQL
   predicate, not just the Python guard), and replaying one token → 200 then
   400.

**Left alone on purpose:** a *new* reset request still does not kill the older
unused link (deliberate, above); and a password reset does **not** spend
outstanding *invite* tokens — an invitation is the inviter's intent, not the
invitee's credential, and destroying it because someone reset their password
would cancel other people's work for no security gain.

5 tests added; the two reproduction tests fail when the fix is reverted, while
the three "already correct" assertions pass either way — which is what makes
them worth having. Backend 321 → 326 passed, ruff clean.

---

## D-105 — Offline sync resolved content in the wrong tenant (Phase 23)

**First defect outside the auth surface**, after three phases of auth work. The
brief was breadth: sync, gamification, admin CRUD.

**The defect.** `progress.start_session` scopes level lookups by the request's
active tenant:

```python
level = repo.get_level(db, level_id, getattr(ctx, "organization_id", None))
```

and `repo.get_level` with `None` matches **only** platform content
(`Level.organization_id IS NULL`). That is the right fail-closed default. The
online route passes the context; the offline route did not:

```python
session = progress.start_session(db, user, ..., source="offline")   # no ctx
```

so a school's own level was unreachable through sync:

```
online  POST /api/v1/progress/sessions {"mode":"level","level_id":<school level>} -> 201
offline same level via POST /api/v1/sync/events                                   -> rejected not_found
```

The app shows per-event `rejected` as "couldn't sync". A student inside a school
could start a level in the app and it worked, but the same level answered while
offline never synced. Platform content was unaffected, which is exactly why it
survived four phases of testing: every test and every manual check used platform
levels.

**Not a cross-tenant leak, and worth saying so.** Passing `None` *narrows* to
platform-only; it does not widen to another tenant's rows. So this is a
functional gap, not a security hole. Classification matters: calling it a
vulnerability would be the same overclaim D-098 caught earlier, and it would
have pushed the fix toward "add a permission check" when the actual bug was a
forgotten argument.

**Fixed** by threading the request context from the sync route through
`ingest_batch` → `_ingest_one` → `_handle_attempt` → `start_session`, the same
context the online route passes. `ctx` stays optional on the service functions
so direct callers keep working; the HTTP route always supplies it.

**The tests assert symmetry, not statuses.** "The offline path accepts what the
online path accepts" and, crucially, "the offline path *refuses* what the online
path refuses" — the second one stops the fix from degrading into "offline
ignores tenancy". A third test pins platform content (the case that never broke),
and a fourth pins that unlock rules still apply offline.

**A wrong test caught by being suspicious of a pass.** My first lock test
created a `level_prerequisites` edge and expected `level_locked`. It passed
without the lock existing (`processed`) — because `_is_unlocked` reads
`level.unlock_rule`, not the edge table; the edge alone means nothing. The
fixture was wrong, not the code. Recorded because "the test passed" is not
evidence when the test is what's broken, and this one failed *loudly* only
because it asserted `rejected` rather than `processed`.

4 tests added; 2 fail when the context threading is reverted, and the two
"already correct" assertions pass either way. Backend 326 → 330 passed, ruff
clean. Phase 23 continues: gamification and admin CRUD are next.

---

## D-106 — Free practice ignored the tenant, in the branch next to the fixed one (Phase 23)

**Found by following D-105 one line further instead of stopping at the fix.**
`start_session` has two branches. The level branch scopes its lookup to the
caller's tenant; the free-practice branch did not:

```python
# level branch
level = repo.get_level(db, level_id, getattr(ctx, "organization_id", None))

# free branch  <- D-106
if get_node(db, node_id) is None:      # no tenant => platform-only
    raise AppError(404, "not_found", "Topic not found")
```

`get_node(None)` matches platform content only — the correct fail-closed
default — so, like D-105, this was never a leak. It meant a school member could
not practise a topic their own school had published:

```
FREE practice on an ORG topic (online, member): 404 not_found
```

Worse than D-105 in one respect: this one was reachable **online**, and the
content browser listed the topic as available. The UI offered it and the API
refused it.

**Fixed** by passing the active tenant, mirroring the sibling branch immediately
above. Two branches of one function disagreeing about tenancy *is* the bug.

**Why this is recorded separately rather than folded into D-105.** The first fix
threaded `ctx` through the sync path. That change would have silently routed
sync's free-practice branch into the same `not_found` — it would have fixed one
path and left the other, which is the pattern D-103 already caught once. Testing
the free branch *after* changing what it receives is the only way to notice.

**The generalisable rule, now confirmed three times this project** (D-101's two
MFA entry points, D-103's two membership lookups, D-105/D-106's two
`start_session` branches): when a function takes a context that changes *which
rows are visible*, audit **every branch inside it**, not only the branch the
caller happened to be exercising. If two branches of one function look up
"related content", they must receive the same scoping argument.

5 tests added; 3 fail when the scoping is reverted, while "a non-member still
cannot" and "platform content still works" pass either way — the two assertions
that would catch an over-correction. Backend 330 → 335 passed, ruff clean.

---

## D-107 — Admin writes were not bound to the caller's tenant (Phase 23)

**The only cross-tenant *write* found in this project so far.** Earlier tenant
work (D-079–D-084, Phase 18) attacked isolation hard, and Phase 23's brief was
the least-visited surface: admin CRUD.

`require_admin_permission("org.manage")` answers one question — does this user
hold `org.manage` *somewhere*. It does not bind the request to a tenant. The
`org_detail` GET knew that and said so in a comment:

```python
# Tenant staff may only open their own org; platform staff (no org
# state) may open any. Otherwise this page is an org-enumeration
# oracle that leaks other schools' names and member lists (D-080).
acting_org = getattr(request.state, "organization_id", None)
org = None if (acting_org and acting_org != oid) else repo.get_organization(db, oid)
```

None of the **six write routes beside it** had the equivalent. An `org_owner` of
school A:

```
POST /admin/orgs/<school B>/invite  ->  303  saved=Invitation+sent
victim membership in TARGET org after attack: ('teacher', 'invited')
```

Reading school B's page was 404. Writing a member into it worked, with the
audit line recording it as a normal invite. The same gap covered `status`
(suspend another school), `plan`, `members`, and `members/{id}/role` — the last
one meaning an org owner could change the **role of another school's member**.

**Fixed** with one helper, `_assert_acting_org`, called by every org-scoped
write: platform staff (no active tenant) act anywhere, tenant staff act only
inside their own tenant. Refusal is **404, not 403** — a 403 would confirm the
id belongs to a real organization, which is the enumeration D-080 was guarding
against on the read side.

**Why a helper and not five inline checks.** D-080's check was written inline in
the GET and that is precisely why the POSTs never got one: the rule lived in a
route, not in the code that all routes share. Now a route that forgets to call
the helper is caught by a table-driven test that enumerates the write routes and
asserts each refuses a foreign org — so the next route added fails in CI rather
than in production.

**Third instance of the same pattern in this project** (after D-101's two MFA
entry points and D-103's two membership lookups, and D-105/D-106's two
`start_session` branches): a rule applied to *one* of a pair. The recorded
lesson is unchanged and now has a fourth data point — when a rule is about
"which tenant/user does this affect", put it in a function every handler calls,
never inline in the handler that happened to need it first.

5 tests added; 3 fail when the guard is stubbed out, including the table-driven
coverage test. Backend 335 → 340 passed, ruff clean.

### Phase 23 sweep — what the rest of the admin surface already does right

D-107 was found in `orgs/admin_router.py`, so the interesting follow-up question
was whether the same shape existed in the other five admin routers. Probed as an
`org_owner` of school A holding ids that belong to school B, with the tenant
cookie pinned to A:

| Surface | Attempted against another school | Result |
|---|---|---|
| `/admin/levels/{id}/publish`,`unpublish`,`delete` | y | `error=Level not found`, nothing changed |
| `/admin/content/{id}/publish`,`delete` | y | `error=Node not found`, nothing changed |
| `/admin/badges/{id}`, `/delete` | service → `get_badge(…, org)` | scoped |
| `/admin/questions`, achievement routes | `_scoped_node` / `get_achievement(…, org)` | scoped |
| `/admin/orgs/*` (6 writes) | y | **was open — D-107** |

The reason the others were safe is worth recording, because it is the same
lesson as D-107 stated positively: each of them fetches the object **through a
tenant-aware getter inside the service** (`repo.get_level(db, id, org)`,
`_scoped_node`, `repo.get_badge(db, id, org)`), so the check cannot be forgotten
by a handler. The orgs router was the outlier — it took `org_id` from the URL and
passed it straight to the service as the subject, with no getter in between.

**Rule of thumb this phase settles:** a route that accepts an id from the URL
must load the object through the same scoped getter used elsewhere before acting
on it. If the id is the *subject* of the call rather than something looked up,
that is the smell.

---

## D-108 — The tenant switcher: invisible on the dashboard, and unescaped where it did render (Phase 23)

**Two defects on one feature**, found by chasing D-107's neighbourhood into
`admin/switch_org.py`.

**Defect 1 — the switcher was missing from the page everyone lands on.**
`/admin/` was gated on `get_admin_user` alone. That dependency validates the
cookie and returns the user, but unlike `require_admin_permission` it never sets
`request.state.admin_user`, and `admin_scope` builds the switcher from exactly
that attribute:

```python
user = getattr(request.state, "admin_user", None)
if user is None:
    return {"active_org": None, "org_options": []}
```

So a user in two schools got no switcher on the dashboard and had to navigate
somewhere else before they could change tenant. The graceful degradation is
correct for pages rendered outside the gate — what made the bug invisible is
that it degrades to *nothing* rather than to an error.

**Defect 2 — the no-JS fallback answered 500 to every request.** Same mistake,
one level down: `/admin/switch-org` GET depends only on `get_admin_user` and
read `request.state.admin_user.id` directly, so it raised `AttributeError`.
Nothing links to it (`base.html`'s `<noscript>` shows a button; the `<select>`
is what submits), so it was dead code that could not have worked if reached.

**Defect 3 — that same page is the only admin page without autoescaping.**
Every other admin page renders through Jinja. This one concatenates HTML:

```python
f'<button>{o.name}</button>'                                  # org name, raw
f'<input type="hidden" name="next" value="{_safe_next(next)}">'  # attribute, raw
```

An organization name is admin-supplied text that reaches every other admin's
browser, so raw interpolation there is **stored XSS inside the admin panel** —
the exact class Phase 18 fixed in the CMS markdown renderer (D-082/T12), in the
one place that does not go through the escaping template engine. `next` is
equally unescaped and lands inside a `value="..."`, so a quote breaks out of the
attribute.

Neither of these was reachable through the UI, which is why they survived:
one page is unlinked, the other failure is a silent omission.

**Fixed:** dashboard gated on `require_admin_permission("users.view")` — held by
every non-student role in the 0002 seed, so it means "may land on the admin
home"; the fallback reads the injected dependency instead of the attribute; and
all three interpolations are entity-escaped with `html.escape(..., quote=True)`.

**Deliberately not fixed:** the fallback is still not linked from anywhere.
Wiring it into the `<noscript>` block is a UI decision and the `<select>` already
submits without JS via its `<noscript>` button. What is fixed is that it is no
longer a 500 and no longer unescaped, so it is safe the day someone links it.

**The lesson, which is about *where* a fix belongs.** D-107's guard went into a
helper so no handler can forget it. This one goes further: the correct
conclusion from "one page out of thirty concatenates HTML" is not "escape that
page" but "no page should concatenate HTML". Left the string-building in place
because it is self-contained and now escaped, and recorded that a Jinja
`switch_org.html` is the real fix — the same reason the rest of the admin
panel was right by default and this one was not.

7 tests added; 6 fail when both fixes are reverted, including the 500. Backend
340 → 347 passed, ruff clean.

---

## D-109 — A crash mid-send stranded the email forever (Phase 23)

**Found in the email admin surface**, the last of the six admin routers.

`drain` claims a row by committing `status="sending"` *before* calling SMTP, and
only the `except` arm puts it back:

```python
row.status = "sending"; row.attempts += 1; db.commit()
try:
    sender.send(...)
except Exception:
    row.status = "queued"     # never runs if the process dies
```

The `except` arm covers exceptions. It does not cover the process ceasing to
exist — `os._exit`, SIGKILL, a container eviction, a host reboot, a worker
restart during the call. Then:

```
after a crash mid-send, status = sending (orphan)
drain summary: {'sent': 0, 'failed': 0, 'skipped': 0}    # not even selected
row still: sending - drained again? NO
```

`drain` selects only `queued`/`failed`, so the row is invisible to every future
run. For a verification or password-reset mail that is **a user permanently
locked out**, with no error logged and nothing red in the admin.

**Why the admin retry button did not already cover this.** It lists `sending`
under the status filter — so the row *looks* actionable — but `retry_now` never
resets a live send, and it should not: resetting a genuinely in-flight row is
how you double-send. Recovery had to be automatic and time-based, because the
person who notices the problem is the user who never got the mail.

**Fixed** by ageing the claim: `sending` older than `STALE_CLAIM_MINUTES` (15)
returns to `queued` at the start of each drain, before new work is claimed.

**The two obvious-looking alternatives, and why not:**

1. *Add a `claimed_at` / heartbeat column.* The table has no `updated_at`, so
   age has to come from `created_at` — but a schema change to solve what a
   bounded timeout solves is unjustified, and the timeout errs in the safe
   direction (a possible duplicate attempt) rather than the unsafe one (a
   permanently stuck queue entry). Recorded so the next reader does not
   re-litigate it.
2. *Have the admin retry reset `sending` rows.* Rejected: it cannot tell a dead
   claim from a live one, so a human clicking "retry" during a slow SMTP call is
   a double-send.

**Note the shape is the same as D-101/D-104**: state was written to the database
to claim work, and nothing was responsible for un-claiming it if the claimer
died. Any `status = 'in_progress'` that a *process* sets needs a timeout, unless
a lease is held. That is now written down.

5 tests added. Two fail without the fix. The other three pass either way on
purpose: they assert a **fresh** claim is not stolen, an already-`sent` row is
not re-sent, and a failing sender still leaves the row retryable — the three
ways a recovery mechanism can do more harm than the bug it fixes.

Backend 347 → 352 passed, ruff clean.

### D-108 follow-up — removing the pattern, not just the instance

D-108 fixed the stored XSS by escaping three interpolations in a page that was
built with f-strings. That is the wrong altitude, and the decision recorded it as
such. Done properly now: `switch_org.html` is a Jinja template extending the
shared admin layout, and the router returns
`templates.TemplateResponse(...)` like every other admin page. The hand-built
HTML is deleted, so there is no longer a route in the admin panel where
autoescaping does not apply.

**Why this matters more than it looks.** The escaped version and the templated
version behave identically today. The difference is what happens next: an
escaped string is safe only until someone adds a fourth interpolation and forgets
the `html.escape` call, and the code gives no hint that it was ever needed. A
template makes safety the default — the reviewer of a future edit sees
`{{ org.name }}` and nothing about it looks dangerous, because it is not.

**Two guards, at two different levels:**

* `test_the_fallback_is_rendered_through_the_template_engine` asserts behaviour
  only the template path produces (`<!doctype html>`, the shared nav), so a
  regression to concatenation fails.
* `test_no_admin_module_builds_html_by_concatenation` greps the whole
  `app/modules` tree for `HTMLResponse(f"` and friends. It cannot prove a new
  page is safe; it proves nobody reintroduced the pattern that made escaping
  opt-in.

The grep guard is deliberately crude — a determined author could evade it. That
is fine: it is there to catch the *accidental* reintroduction, which is how
D-108 happened, not to defeat someone trying to bypass it.

**Also verified in this pass, and left alone:** the roles matrix
(`/admin/roles`, `POST /admin/roles/{id}/permissions`) rewrites *global* role
permissions with no tenant scoping — which looked like a privilege-escalation
path. Probed it: `settings.manage` is held only by the platform roles in the 0002
seed, so an `org_owner` gets 403 and no change is written. The missing scoping is
real but currently unreachable, so it is recorded here rather than "fixed" with a
guard that would be dead code today and untested by construction. If a future
release grants `settings.manage` to an org role, that decision has to come back
to this paragraph.

Backend 352 → 354 passed, ruff clean.

---

## D-110 — A queued event was drained under whatever tenant was active at send time (Phase 24)

**Found by auditing the Flutter client** — the last surface with no review, and
the first defect this project has found that is *not* server-side.

The client's queue row holds `event_id`, `type`, `payload`, `seq`, `status`,
`attempts`, `lastError`, `clientTimestamp` — and **no tenant**. The tenant exists
only on the wire, as the `X-Organization-Id` header that
`AuthInterceptor.onRequest` attaches when the request is sent.

So a user with two schools, doing nothing unusual:

1. offline, in school A, practise a level and answer questions (events queue);
2. reopen the app, switch the active tenant to school B (D-076);
3. the next drain posts A's events with `X-Organization-Id: B`.

```
drain while active tenant = A : ('processed', None)
drain while active tenant = B : ('rejected', 'not_found')   <- A's level
```

The sync engine treats `rejected` as quarantine — "never blindly retried"
(`sync_engine.dart`, OFFLINE_SYNC_DESIGN §5) — so the completed practice was
silently discarded and the only surface is a "couldn't sync" count. Silent data
loss for the student, and a support ticket that looks like a client bug.

**D-105 made this reachable.** Before that fix the sync path had no tenant at
all, so *every* school level came back `not_found` and the interaction was
invisible behind a bigger failure. Making the offline path work exposed the case
where the tenant changes between enqueue and drain. Worth stating plainly: a fix
can create the conditions for the next bug, and the only defence is testing the
newly-working path in the states it can now reach.

**Fixed on both sides — client-only would move the bug, server-only cannot work:**

* **client**: the tenant is read from storage *at enqueue time* and stored on the
  row (`sync_queue.organizationId`, schema v3); `postEvents` carries it as
  `organization_id`; `drain` groups the batch by tenant and posts one request per
  group, so a queue spanning a switch syncs both halves correctly.
* **server**: the batch's declared tenant becomes the ingest context, replacing
  the header for that request — **after** checking the caller is a member of it.

**What the tests pin, on both sides.** Server: an event drains under its own
tenant after a switch; a batch naming a non-member tenant is `403`; naming a
tenant must not let content resolve outside it; and a batch with no declaration
still follows the header (older clients). Client: `enqueue` stamps the active
tenant; a later switch does not relabel a queued row; a queue spanning two
tenants produces two POSTs and clears both.

**Deliberately preserved:** a client that predates the field keeps working —
`organization_id` is optional, so `attempts` falls back to the header. The
migration sets existing rows to NULL for the same reason.

**A correction to my own reading of this repo.** While checking the Dart side I
concluded from `app/.gitignore` ("Generated code … is COMMITTED") that
`app_database.g.dart` was missing from the repo and would break a fresh clone.
That comment is stale wording: D-038/D-039 decided the opposite — no codegen is
committed, and `build_runner` runs locally before `analyze`/`test`, as
PHASE_PROGRESS and README both say. I stated a conclusion before reconciling it
with the decision log. Recorded because it is the same error as the bad probes
earlier: a plausible signal read as proof.

**Client verification: now verified locally (§2.4).** No Flutter or Dart
toolchain exists in this sandbox, so the Dart half was static-reviewed only
until the user ran it: `build_runner` wrote 56 outputs, `flutter analyze` was
clean, and `flutter test` passed **91/91** — 85 from the base tree plus the six
new tests, on commit `302d87f`.

Getting there took three attempts, and the failures were mine, not the
machine's. The first two runs reported **+85** because the checkout had not
moved: `git fetch` updates remote refs, not the local branch, and
`git checkout` of the branch already checked out changes nothing — the 37
commits never arrived. The tell was arithmetic I could compute without a Dart
toolchain: the base tree declares 85 tests, and this branch declares 91. A run
that reports 85 is describing a tree that does not contain the new tests, and
no amount of "All tests passed!" makes that a verification. **A green count that
matches the old baseline is evidence of the wrong checkout, not of passing
tests.**

**Two weaknesses found in my own Dart tests before handing them over**, both the
kind that `flutter test` would not have caught:

1. `engineWithOrg(...)` was added to `main()` and then left unused — the D-110
   tests construct their own engines. Harmless at runtime, but `unused_element`
   is exactly the warning that gets ignored in a wall of warnings, so I removed
   it instead of leaving it for the analyzer's first run to surface.
2. The "switch does not relabel" test asserted `batchOrgs.first == 'org-A'`.
   `batchOrgs` records *every* POST including the attempt that failed with a
   network error — so the assertion was satisfied by the pre-switch failure
   alone, before the drain under B ever happened. It would have passed with the
   fix reverted, and a fast `flutter test` green would have meant nothing. Now it
   asserts the queued row still reads `org-A` after the switch, then asserts
   `batchOrgs.last` (the POST that actually ran post-switch) says `org-A` as
   well.

The general lesson, already recorded for the Python probes: an assertion that
can be satisfied by the setup is not a test. `flutter test` cannot tell me
whether an assertion is the *right* one — that has to be read.

---

## D-111 — One school refusing a batch aborted the whole drain (Phase 24)

**D-110's fix created the reachable state for this one**, which is why it is
recorded straight after it rather than as a separate sweep.

D-110 made each queued event carry its tenant and made the drain post **one
batch per tenant**. Before that, a batch could not be refused for a
tenant-membership reason at all: there was one tenant, the header's, and the
user had to belong to it to get that far. So the new loop met a new failure —
and it met it outside any per-group guard.

The case is ordinary: a student has work queued in two schools, and loses their
place in one (removed by a teacher, or the school stops paying). Probe:

```
still a member of A, declare A : ('200', 'processed', None)
still a member of A, declare B : ('200', 'processed', None)
REMOVED from A,  declare A : ('HTTP', 403, 'forbidden')     <- queued work in A
REMOVED from A,  declare B : ('200', 'processed', None)     <- B is fine
```

The server is right to refuse 403 — the user genuinely is not a member. The
fault is entirely in `drain`, whose group loop sat inside one `try` that wrapped
the *whole* drain:

1. A's 403 threw out of the loop, so **B's batch was never posted** despite B
   being perfectly valid. Work for a school the user still belongs to stalled
   behind an unrelated refusal.
2. `getChanges` never ran either, so the changes feed stopped for that drain.
3. The exception was not `network`, so it took the `_backoff()` path — the
   engine reported **"offline"** (the home screen says "Offline — will sync when
   back online") when the device was online, and backed off to 5 minutes.
4. Nothing distinguished the state, so the same batch was retried on every
   resume, refused 403 again, forever.

**The fix, and the judgement in it.** Each tenant's group now has its own
`try`; a non-network refusal parks *that group only* and the drain continues.
`network` still rethrows, because when the transport is down nothing will work
and backing off is correct.

The refusal is recorded as a new status, **`blocked`**, not `rejected`:

* `rejected` means "this event is bad, never send it again" (§5). Quarantining
  here would destroy recoverable work — a re-invite makes it sendable again —
  and silently losing the student's practice is precisely what D-110 was raised
  to stop. Recreating that loss one commit later, for a better reason, would
  still be the same bug.
* `pending` would be wrong the other way: it is re-selected by every drain, so
  the 403 loop above would remain, just without the abort.
* `blocked` leaves the normal selection, gets its own `blockedCount`, and is put
  back to `pending` by an explicit forced sync — the "Sync now" button is the
  one signal available that the situation may have changed.

Two follow-on decisions that keep the status honest: `blocked` counts as
*still open* in `_markSyncedLocalSessions` (a local session must not be labelled
`synced` for answers the server never accepted), and the home indicator gains a
"could not be sent" state after "pending" — saying "pending" forever would be a
lie, and saying nothing would be the silent loss again.

**Verification.** The server half is thin here — the 403 is correct behaviour
and needed no change; the defect is client-side. Three Dart tests cover it (a
refused tenant does not stop the other; a forced sync retries blocked work; an
unforced drain does not spin on it), and they now run green locally as part of
the 91/91 above.

Honest limit: a passing run proves the tests execute, not that they *discriminate*.
The Python defects each had a reverted run showing specific tests fail; for
these three I have no equivalent, only the construction argument (without the
per-group guard B is never posted and no row can reach `blocked`). I could not
produce the reverted run because there is no Dart toolchain here. Anyone
touching `drain` should re-do it: flip the guard off, expect these three to
fail, flip it back.

---

## D-112 — the D-110 tests opened two databases per test (Phase 24)

Found by **reading the output of the run that finally passed**, not by a failing
signal. `flutter test` printed `+91: All tests passed!` and, six times over, a
drift warning naming this project's own test file:

```
WARNING (drift): It looks like you've created the database class AppDatabase
multiple times. When these two databases use the same QueryExecutor, race
conditions will occur and might corrupt the database.
#5  _d110Tests.<anonymous closure>.<anonymous closure>
    (sync_engine_test.dart:255:12)
```

Cause, and it was mine: `_d110Tests()` was called at the top of `main()`, and
`package:test` **cascades a root-level `setUp` into nested groups**. So every
test in that group built two `AppDatabase` instances on one in-memory executor —
one from `main()`'s `setUp`, one from the group's own. Drift warns because two
handles on one executor can genuinely race.

Why it survived three reviews: the warning does not fail anything, and I could
not run the file, so the one artefact that could have shown it was the artifact
I did not have. The green count said nothing about it. That is now a pattern
worth naming — **this phase produced three defects whose only symptom was
output nobody was required to read**: a test group that could never run (D-110's
own dead `_d110Tests`), an assertion the setup already satisfied, and this.

Fix: the group is registered inside `main()` after the six existing tests, so it
inherits the single root `setUp`/`tearDown` like every other test in the file.
Its engines are named `tenantEngine` — `engine` is `main()`'s `late` field, and
shadowing it compiles but invites exactly this kind of confusion.

Verified structurally here (12 test declarations, 1 `setUp`, 1 `tearDown`, one
group, pre-existing tests byte-identical to the backup); the next local run
should be `+91` with no drift warning.

`practice_flow_test.dart` uses the same "helper called from `main()`" shape for
`_offlineBannerTests()`. Checked: it constructs no `AppDatabase`, so it produces
no such warning, and I left it alone rather than tidying a file for symmetry —
a test file changed for neatness is a test file that needs re-running.

---

## D-113 — the content cache was not scoped to a tenant (Phase 24)

Found by asking the D-110 question of a different table: **which fact does this
row not carry, that it is silently borrowing from the present?** The queue row
was missing its tenant. `cached_nodes` and `cached_questions` are missing theirs
too — they are keyed by content id alone, and content ids are only unique per
tenant. Platform content is shared (`organization_id IS NULL`), but school A's
topics and questions are A's.

So, with the network down (the only time the cache is read as the primary
source, not a fallback):

1. In school A, browse a topic and practise it. A's nodes and questions are
   cached, **including the answer schema** used for offline adjudication.
2. Switch to school B. Online, B's tree is fetched and merged over the top of
   A's (writes are upserts and nothing is deleted), so A's rows stay.
3. Go offline inside B. `fetchTree`, `fetchNode` and `fetchQuestions` all fall
   through to the cache, which has no tenant predicate — **A's topics and
   questions are served inside B**, with A's answers attached.

**What kind of defect this is.** Not a cross-tenant *leak*: it is the same user's
own device, their own prior session, and every row was content the server had
already shown them. It is a **tenant-scoping (functional) defect**: content from
a school they are currently not in is presented as that school's content, which
mis-attributes work and can put a student on material their current school does
not assign. The answer schema being cached is what makes it more than a display
staleness issue — a local verdict is computed from it.

**Fix**, same shape as D-110: the cache records where a row came from.

* `cached_nodes.organization_id` and `cached_questions.organization_id`
  (schema **v4**), stamped from `TokenStorage.readActiveOrg()` **at fetch
  time**.
* Reads take `_belongs(column, org)` — the row's tenant, or platform (`NULL`),
  which every tenant may see. This mirrors the server's `_visible_to`
  (`ContentNode.organization_id IS NULL OR = org`), so the cache cannot become
  more permissive than the API it mirrors.
* The prune step (`questions removed server-side`) takes `_sameTenant`, so a
  refresh inside B never deletes A's rows. Getting this one wrong would have
  re-created the bug in the opposite direction — a cache that empties itself on
  every tenant switch.
* `NULL` from `storage == null` (tests, and the pre-upgrade case) means platform,
  which is the narrower view, matching D-110's choice.

**Migration note:** v4 leaves existing rows `NULL`, i.e. visible to everyone.
That is a deliberate trade — content downloaded before this version keeps
working rather than being declared foreign — and it means the sharing behaviour
persists for already-cached rows until they are re-fetched online.

**Verification: executed locally, on `9e6a187`.** `flutter analyze` clean and
`flutter test` **96/96** (the 85 the base tree declares, plus 6 for D-110/D-111
and 5 here). The five tests drive the real repository through a scripted
`HttpClientAdapter`, so the prune DELETE under test is the repository's own; the
fourth performs an online refresh that would delete A's row under the old code.

Two rounds were needed, and both failures are worth keeping:

* `flushSync`-style guesswork did not cause the first one — the analyzer did,
  in one second: I had typed `NullableTextColumn`, which is not a drift class.
  The generated type for a nullable string column is `GeneratedColumn<String>`.
  Fixed in `9e6a187`.
* The count told me nothing about whether the tests *discriminate*. That still
  rests on the construction argument above, so anyone touching the prune or
  `_belongs` should revert it and watch these five fail before trusting them.

**Not changed, on purpose:** nothing clears the cache on logout or tenant
switch. Deleting a student's downloaded content because they glanced at another
school would be a worse bug than the one being fixed; scoping the reads is
enough, and the rows stay available if they switch back.

---

## D-114 — the level list was not scoped to a tenant (Phase 24, server)

Found by asking the D-110/D-113 question of the *server* this time: which
response is built from a query that never learned about tenancy?

`GET /progress/levels` → `levels_payload(db, user)` → `repo.list_levels(db,
status="published")`. **There is no tenant parameter anywhere in that chain.**
It lists every published level in the database. The same call feeds
`GET /sync/changes`, and that endpoint's `content_versions` blocks selected
every published node and question, also unscoped.

Probe, user is a member of schools A and B, acting as A:

```
GET /progress/levels  (tenant A)
  returns: ['LEVEL-a', 'LEVEL-b', 'LEVEL-c']      <- c is a school they are not in
  A's response == B's response: True              <- the tenant has no effect
start school C's level (tenant A): 404 not_found  <- enforcement disagrees
```

**Disclosure, not escalation.** D-105 had already scoped the *session* path —
`start_session`, `submit_answer`, `complete_session` all resolve the level
through `get_level(db, level_id, ctx.organization_id)` — so a level from
another school is refused with `not_found`. What leaked is the list: names,
ids and content versions of other schools' curriculum, which also made the UI
offer levels that 404 on tap. Saying "you can play another school's levels"
would be false; saying it is harmless would be false too, because a student's
level list is exactly where another school's curriculum gets named.

**Fix.** `list_levels` takes `organization_id` and narrows with
`IS NULL OR = org` — the same rule the content API already uses, so platform
content stays shared and a null tenant sees platform only.
`levels_payload` and `changes_payload` thread it from `request.state`, and both
routers now take `Request` (neither did, which is *why* the tenant could not
have been available).

**Pattern count: six.** D-101, D-103, D-105/D-106, D-107, D-110, D-114 — the
rule applied to one half of a pair. Here the half that was fixed (session
entry) and the half that was missed (the list that offers it) disagreed so
completely that the list advertised content the entry point then refused.

**Verification:** `backend/tests/test_levels_tenant_scope.py`, 5 tests,
**364 passed** overall, ruff clean. Reverting the fix fails **4 of 5**:

```
test_the_level_list_includes_only_the_active_tenant          FAILED
test_two_tenants_do_not_get_the_same_level_list             FAILED
test_platform_view_shows_platform_levels_only               FAILED
test_sync_changes_content_versions_are_scoped_too           FAILED
test_starting_a_level_from_another_school_is_still_refused  passed
```

The fifth passes either way **by design**: it pins D-105's refusal, which was
never broken, so it must not start failing. A reader who counts failures as
"proof of coverage" would misread it, so it is called out here.

**Two mistakes of mine in the same hour, both worth recording:**

1. The first version of the probe printed `nodeB in node_ids(cB)` where it meant
   `cA`. It reported a leak that was not there and would have sent me fixing
   nothing. Reading four lines of my own probe caught it.
2. Reverting the fix with `git checkout --` **discarded the uncommitted fix
   itself**, because nothing in this phase is committed until the end. I had to
   re-apply it from the patches. The lesson is not "don't revert to prove a
   test"; it is "commit first, then revert" — a revert is a destructive
   operation now that the working tree is the only copy.

---

## D-115 — rewards were read across tenants (Phase 24, server)

Found by following `changes_payload` from D-114: it calls
`gamification.rewards_payload(db, user)`, which had no tenant parameter either.

**Every table it reads carries `organization_id`** — `xp_ledger`,
`coin_ledger`, `badges`, `achievements` — and none of the queries used it.
`last_balance` filtered on `user_id` alone and ordered by `created_at DESC`, so
the **globally newest** ledger row won.

Probe: a student earns 100 XP / 50 coins in school A, then 7 XP / 3 coins in
school B.

```
active tenant A : xp=7   coins=3     <- their A balance, replaced by B's
active tenant B : xp=7   coins=3
no tenant       : xp=7   coins=3
```

And a badge whose `organization_id` is A appeared in B's badge list.

**This is worse than D-114, and different in kind.** D-114 disclosed other
schools' *titles*; this shows the user a *number* that is wrong, in the same
place a correct number used to be, with nothing on screen saying which school
it belongs to. A student who earned 100 XP cannot see the 100. The tests for
rewards could all have passed with any number in it — "did I get a balance
back" is not the property that matters.

**Fix.** `last_balance`, `user_badges` and `user_achievements` take
`organization_id` and apply the same `IS NULL OR = org` rule used since D-114,
so platform rewards stay everyone's and a school's stay its own.
`rewards_payload` threads it from both callers (`GET /me/rewards` and
`/sync/changes`), both of which now take `Request`.

**Pattern count: seven.** In the same module, `leaderboard` already scoped its
XP query by tenant while `rewards_payload` three functions above it did not.
The rule was understood and applied to one half of a pair — again.

**Verification:** `backend/tests/test_rewards_tenant_scope.py`, 5 tests,
**369 passed** overall, ruff clean. Reverting the fix fails **3 of 5**; the two
badge/achievement tests still pass because those are separate queries, so a
revert of one function is not expected to break them.

**And one of those five was not discriminating at first.** The
platform-view test seeded the platform row *after* the school row, so
"newest row wins" happened to return the right answer and the test passed with
the bug present. It was caught by re-running the revert and noticing the
failure count had changed between attempts. Fixed by seeding the platform row
first, which is now documented in a comment in the test itself. That is the
fourth time this phase has found an assertion its own setup satisfied — the
most common mistake here is not a wrong fix, it is a test that cannot fail.

---

## D-116 — practice sessions were never stamped with a tenant (Phase 24, server)

Found by sweeping rather than by following one endpoint. Seven instances of the
same pattern in this phase made the next step obvious: stop looking, start
enumerating. A script listed every `select(<tenant-bearing model>)` in
`backend/app/modules/` whose statement never mentions `organization_id` — 34
candidates, most benign (idempotency lookups, user-by-email). Two were not, and
one of them led here.

**The defect, as a student meets it.** A student with two schools, working:

```
start a session in school A                                  : 201
start school B's level, acting as B                          : 409
  {"error": "session_in_progress",
   "details": {"session_id": "<A's session>"}}
```

An open session in A blocks *every* new session in B, and the 409 hands over
A's session id. Nothing crosses users and nothing is destroyed: B's work simply
cannot begin until the student returns to A and finishes or abandons what is
open there. It is a functional defect with an information side-effect.

**The root cause is a write, not a read.** `start_session` built the session
without `organization_id` — the column existed from the start and was never
filled. So the tenant was *unknown*, and the read-side fix could not have been
made alone: `active_session(db, user.id)` filters on user and status because
those were the only facts that existed. Worse, `complete_session` already asks
the tenant-aware question —

```python
level = repo.get_level(db, session.level_id, session.organization_id)
```

— and since `session.organization_id` was always `None`, that call silently
degraded to the platform view for every session ever run. A filter that is
always given `None` does not fail; it just never narrows.

**Fix.** `start_session` stamps the tenant, `attempts` inherit it,
`active_session` narrows with `IS NULL OR = org`. Platform sessions remain
reachable from any tenant so pre-upgrade work is not orphaned.

**Backfill (migration 0015).** Old sessions genuinely do not know their tenant.
The only surviving evidence is the level they ran against, and `level_id` was
already tenant-checked at start (D-080), so attributing a session to its level's
school is sound rather than a guess. Free-practice sessions have no level and
stay `NULL`; the residual cost is that one such session, left open before the
upgrade, can still block a new session in a school until it is finished.

**A mistake worth keeping.** My first migration also backfilled
`user_level_progress`, and my first service patch wrote a tenant onto
`UserLevelProgress(...)` — a column that does not exist. The sweep had flagged
`user_level_progress` only because `organization_id` appears elsewhere in that
file. `pytest` failed loudly on the insert, which is the good outcome; the
lesson is that the sweep produces *candidates*, and I treated one as a finding
without checking the model. It also produced a correction: that table needs no
tenant column at all, because it is keyed by `level_id`, which is already
scoped.

**Verification:** `backend/tests/test_session_tenant_scope.py`, 4 tests,
**373 passed** overall, ruff clean. Reverting fails **3 of 4**; the fourth pins
"the same school still refuses a second session" — the guard that was never
broken and must keep working, so it passes on both sides by design.

**Pattern count: eight.** And the eighth came from enumeration rather than
inspiration, which is the point: one-at-a-time discovery found seven, and the
sweep found the eighth in an hour.

---

## D-117 — a test imported a package no requirement provided (Phase 24, CI)

The CI `test` job had been red on every branch, including `signup-page` before
this phase, and it was inherited as "known red". The actual cause, once it could
be read at all:

```
collected 269 items / 6 errors
ERROR backend/tests/test_deployment_posture.py
E   ModuleNotFoundError: No module named 'yaml'
!!! Interrupted: 6 errors during collection !!!
```

`PyYAML` was in no requirements file. It worked locally because PyYAML happens
to be installed on the developer's machine for unrelated reasons — the most
expensive kind of green. In CI the module failed at **import** time, which pytest
reports as a *collection error* and exits **2** for. Exit 2 is also what a
broken workflow step returns, so the check read as "the tests are failing" and
nobody had the line in front of them.

**Getting to the line took some doing, and that is the transferable part.** The
Actions job logs live on a blob host this sandbox cannot reach. The check-runs
annotations API *is* reachable, so a temporary step emitted the failure as
`::error::` lines — `FAILED`/`ERROR` names, the first traceback lines, and any
`ModuleNotFoundError`. That turned "red for months" into one line in one run.
The temporary step is removed in the same change; a diagnostic that outlives its
question becomes the next person's confusion.

**The fix is not the pin.** Adding `PyYAML==6.0.4` fixes today's instance.
`backend/tests/test_dependency_declarations.py` fixes the class: it parses every
module in `backend/tests/` and `backend/app/`, collects the top-level third-party
imports, and asserts each one is provided by a package declared in
`requirements*.txt`.

That check immediately found a **second** instance: `starlette` is imported
directly by fourteen modules (error handlers, security headers, route plumbing)
and was never declared — it arrived transitively through fastapi. A direct
import that depends on another package's pin is how a fastapi minor bump becomes
an `ImportError` at startup. It is now declared, with the reason next to it.

**Verification:** 375 passed, ruff clean. Removing `PyYAML` from
`requirements-dev.txt` fails **both** new tests, so the guard discriminates
rather than merely existing.

**What this cost, stated plainly.** I spent a long stretch trying to reproduce
this failure locally and failed every time — embedded pgserver, a CI-shaped
`TEST_DATABASE_URL`, CI's exact pytest invocation, clean collection under CI's
environment. All of that was wasted motion, because I was reasoning about what
might differ instead of getting the one line of output. The lesson is not "try
harder to reproduce": it is **make the failure say what it is, first**. Ten
minutes of instrumenting would have replaced an hour of theorising.

---

## D-118 — the RLS tests had never run in CI (Phase 24, CI)

Second and last reason the CI `test` job was red, found the same way as D-117:
instrument, then read.

```
tests/test_rls.py — psycopg.OperationalError:
password authentication failed for user "postgres"
```

`_scoped_engine()` built the restricted-role connection by string surgery:

```python
create_engine(str(engine.url).replace("postgres@", f"{SCOPED_ROLE}@"))
```

That works only when the URL carries no password:

```
socket URL : postgres@/postgres?host=...  -> mathtricks_app@/postgres?...   correct
CI URL     : postgres:postgres@localhost  -> postgres:mathtricks_app@...    wrong
```

With a password present, the first `postgres@` substring it finds is the one
formed by *username `postgres`, then `:` , then password `postgres` followed by
`@`* — so the replacement lands on the **password**, and the test connects as
`postgres` with the password `mathtricks_app`. Hence "authentication failed for
user postgres".

**What that means.** The nine RLS tests — which exist precisely to prove the
safety net is real, per D-079 — have **never executed in CI**. They passed on the
developer's machine because a passwordless socket URL happens to make the
substring match the username. This is the same failure shape as D-117 and as the
green test counts earlier in this phase: an environment that makes a test look
green without the test doing anything.

Worse, the fixture already contained the assertion that would have caught it:

```python
assert conn.execute(text("select current_user")).scalar() == SCOPED_ROLE
```

It never ran, because the connection failed first. A guard that is downstream of
the failure it guards is not a guard.

**Fix:** `engine.url.set(username=SCOPED_ROLE, password="")`. The `""` matters —
SQLAlchemy's `URL.set(password=None)` means "leave it unchanged" and would carry
the superuser's password onto the restricted role. Verified on CI's URL shape:
old → `username=postgres, password=mathtricks_app`; new →
`username=mathtricks_app, password=''`.

**Verified locally:** the 9 RLS tests pass, 375 overall. Not verified: that CI
now goes green end to end — that requires the run itself, which is the next
thing to look at rather than something to assume.

**Pattern count, and the one that matters more.** Nine defects now. But notice
what this phase's last three had in common: D-117 (a dependency nobody declared),
D-118 (a role swap that silently kept the superuser), and the earlier `+85`
checkouts. **None of them were product bugs. All of them were the test suite
lying about itself** — and every one was found by making the tool say what
actually happened rather than by reasoning about it. The most useful thing built
in this phase may turn out to be the habit of distrusting a green number.

---

## D-119 — the RLS tests need a password when the server asks for one (Phase 24, CI)

D-118 fixed the URL surgery and the tests *started running* in CI for the first
time. They failed immediately:

```
connection to server at "127.0.0.1", port 5432 failed: fe_sendauth: no password supplied
```

Which is the whole point of D-118 being worth doing: the previous bug had been
hiding this one.

**Cause.** `test_rls.py` creates its restricted role as
`CREATE ROLE mathtricks_app LOGIN NOSUPERUSER NOBYPASSRLS` — no password — and
then connects as it. Locally that works because the test server is reached over
a **unix socket** with `trust` in pg_hba.conf. CI reaches `postgres:18` over
**TCP**, and that image's pg_hba.conf uses `scram-sha-256` for every role:

```
local   all  all  trust
host    all  all  127.0.0.1/32  scram-sha-256
host    all  all  ::1/128       scram-sha-256
```

There is no trust rule for host connections at all, so a passwordless role
cannot log in. Reproduced exactly by flipping a local cluster's host rules to
`scram-sha-256` and pointing `TEST_DATABASE_URL` at it over TCP — one
environment difference, one failure, no guessing.

**Fix**, and the principle behind it: the test should not *assume* whether the
server wants a password, it should read that off the environment it was given.

```python
def _scoped_password() -> str | None:
    return engine.url.password or None      # superuser URL carries one -> server wants one
```

- role created without a password (socket/trust case) → connect with `""`
- `ALTER ROLE ... PASSWORD` the same password the superuser uses (TCP/scram
  case) → connect with it

`ALTER ROLE` takes a constant, not a bind parameter, so the value is quoted as a
literal with `'` doubled. The `ALTER` runs every time, not only when the role is
new, so a role that outlived a database reset still ends up correct — and running
the file twice in a row passes (checked).

**Discrimination, done properly this time.** The first revert attempt "passed",
which looked like the test was not discriminating. It wasn't: the password had
already been written to `pg_authid` and persisted in the role. The honest
experiment needs the role dropped too, because that is the state CI is in:

| setup | result |
|---|---|
| fixed, clean DB, TCP + scram | **9 passed** |
| no `ALTER ROLE`, clean DB, TCP + scram | **1 failed, 2 passed, 6 errors** |
| fixed, socket + trust | 9 passed |

Note the shape of the broken run: `1 failed, 2 passed, 6 errors`. Two tests
passed without ever touching the scoped role, and six errored at fixture setup
rather than failing an assertion. **A whole file can look half-green while the
subject of the file never executed.** That is the third instance of this shape in
this phase (D-117, D-118, and here) and the reason every claim in this phase
names which environment it was verified in.

**Verified locally, both shapes:** 375 passed on CI's shape (TCP, scram, real
password) and 375 passed on the local shape (unix socket, trust). ruff clean.
Not yet verified: CI itself — that is the next run, not an assumption.

**Credit where it is due:** `test_startup_guard_accepts_the_restricted_role` was
the one test that failed rather than errored, because it opens the scoped engine
in the test body instead of a fixture. The failure was legible. Fixtures that
skip themselves on error turn "this never ran" into "2 passed", and that is a
pattern worth watching across the rest of the suite.

---

## D-120 — "visible" was used where "mine" was meant (Phase 25, server)

The most serious finding in this audit, and it was one line away from a fix
already made.

Phase 18 / D-078 added tenant scoping to content by giving `get_node` an
`organization_id` parameter. It answers *"may this org see this row?"* — and the
answer for platform content is **yes**, because the shared curriculum is the
product. That is correct for reading.

Every **write** path then called the same function:

```python
update_node / set_node_status / delete_node / create_question / update_question
    node = get_node(db, node_id, getattr(ctx, "organization_id", None))
```

For a tenant admin, `get_node(..., org)` matches `organization_id IS NULL OR
organization_id = org`. So a school's admin could **edit, publish, unpublish and
hard-delete platform content** — the curriculum every school shares. Verified,
not inferred: a school `org_admin` deleted a real platform node through
`POST /admin/content/<id>/delete` and the row was gone.

The mirror-image half sat in `create_node`, which never set `organization_id` at
all. Root nodes are platform content by default, so **a school's teacher**
(`content.manage` is held by `org_owner`, `org_admin` *and* `teacher`) created a
node and it was stored as platform-wide. Two consequences, both real:

- the school's own content was not theirs — it was visible to every tenant;
- it inherited platform content's permissions, so *any* school could edit or
  delete it, including the school that created it.

So the two halves compose into a full-cycle defect: a tenant can create
platform content and can destroy platform content, without ever touching a
platform account.

**The class.** `get_node(db, id, org)` reads as "the node belonging to this org"
and is not that. It is "a node this org can see". D-078's comment said so
("scoped to what [organization_id] may see") — and five call sites still used it
as an ownership check, because the function's shape invited it: one positional
`organization_id` that means different things depending on which verb you are
about to do. D-114, D-115, D-116 and D-120 are all the same underlying shape in
different modules: **a visibility predicate reused as an authorization one.**

**Fix — ask the question that is actually being asked.** A second, keyword-only
parameter makes the write case explicit and impossible to mistake for the read
case:

```python
get_node(db, id, org)                    # may this org see it   (unchanged)
get_node(db, id, writable_by=org)        # may this org write it (tenant rows only)
get_node(db, id, platform_only=True)     # platform staff writing the platform tree
```

The two writable forms do not overlap: a tenant writes its own rows, platform
staff write platform rows, neither reaches the other's. `create_node` now
derives the owner from the parent — a child belongs to whoever owns its parent —
and stamps `organization_id` for roots from the request's tenant.

**Why not simply give tenant admins `platform_only=False` and check the org
afterwards?** Because that is the same bug with more code: correctness would
then depend on every future caller remembering a second step. The predicate is
the fix.

**Triple-checked against over-correction.** A tenant admin must still be able to
publish and delete **their own** content — locking a school out of its own tree
would be a different, quieter break. `test_a_schools_own_node_stays_editable_by_that_school`
is the guard for that, and it passes both before and after the fix; the other
four tests fail before and pass after:

| test | before | after |
|---|---|---|
| school admin cannot delete platform content | FAIL | pass |
| school admin cannot unpublish platform content | FAIL | pass |
| school admin cannot rename platform content | FAIL | pass |
| content a school creates belongs to that school | FAIL | pass |
| a school's own node stays editable by that school | pass | pass |

**Verified:** 380 passed on the local shape (unix socket, trust) and 380 on CI's
shape (TCP, `scram-sha-256`) against a freshly created database. ruff clean.

**Discipline note.** The first revert attempt restored from `HEAD`, which was the
commit that *contained* the fix — it "passed" and looked like the tests did not
discriminate. The revert has to come from a commit that predates the fix
(`8a1c2a6`), not from "the last commit". Same trap as D-119's persisted password:
the state is part of the experiment, and `git checkout --` is not a revert.

**Residual, stated plainly:** platform content is now read-only for tenant
admins. If a school needs its own version of a shared topic, the model for that
is a per-tenant override — not an edit to the shared row. That is a product
decision and is not built.

---

## D-121 — the same defect one layer down, and it was wearing the opposite mask (Phase 25, server)

D-120 fixed nodes and left questions alone underneath it. Questions had it in a
worse form, and a more interesting one.

**Half one — nobody owned what a school created.** `create_question` set no
`organization_id`, so a question made by a school was stored as platform
content. End to end, through the UI: a school's org_admin creates a node (now
correctly theirs, after D-120) and a question on it, and the question lands with
`organization_id = NULL`. From that moment every school sees it in
`GET /admin/questions`, can open it at `/admin/questions/<id>`, and can edit or
delete it.

**Half two — the write paths had no tenant at all.** `update_question`,
`set_question_status`, `delete_question` and `duplicate_question` all called
`get_question(db, question_id)` with no scope. And `get_question(..., None)`
means *platform rows only*. So the observable behaviour was:

```
school admin edits another school's question  -> refused   (looks correct!)
school admin deletes a PLATFORM question      -> allowed   (catastrophic)
```

Six of the first round of tests passed against the buggy code for exactly this
reason. The write-path tests I had written asserted "another school cannot
DELETE my question" and the buggy code refused — not because it checked
ownership, but because it was looking at the wrong rows entirely. **A test can
pass for the wrong reason and look like coverage.** The two tests that would
have caught it are the ones that ask about *platform* questions and about the
full create-then-delete chain, and those are the two I had to add after the
first discrimination run told me five of my eight tests were not discriminating.

**Fix.** Same predicate as D-120, extended to questions:

- `get_question(db, id, writable_by=org)` on all four write paths — a tenant
  writes only its own rows, platform staff (no tenant) write platform rows;
- `create_question` stamps `organization_id` from the node it lives in, so a
  question can never be more public than its node;
- the list page `GET /admin/questions` is scoped to platform-or-this-tenant —
  it was showing **every school's statements, answers and explanations**, which
  is the content a school pays for;
- the detail page's node lookup is scoped too.

**Discrimination.** Reverted to the pre-D-120 commit (`8a1c2a6`):

| | before | after |
|---|---|---|
| a school's question belongs to that school | FAIL | pass |
| another school cannot see this school's questions (list) | FAIL | pass |
| another school cannot open this school's question (detail) | FAIL | pass |
| another school cannot write to this school's question ×4 | pass (wrong reason) | pass |
| a school admin cannot delete a **platform** question | FAIL | pass |
| full create-→-delete chain across two schools | FAIL | pass |
| a school can still manage its own questions | FAIL | pass |

**Verified:** 390 passed on the local shape and 390 on CI's shape (fresh
database), ruff clean.

**Method note, and the one to carry forward.** D-120's lesson was "ask the
question you are actually asking". D-121's is the next step: **when a test
passes against buggy code, that is information, not a relief.** Six passing
tests were hiding a hole bigger than the one they were written for. The
discrimination step is not a formality to get through — it is the step that
found the real defect.

**Pattern count: eleven.** D-114, D-115, D-116, D-120, D-121 are all *a
visibility predicate used as an authorization one*. `get_node`, `get_question`,
`list_levels`, `user_badges`, `active_session` — five different functions, one
mistake, and in every case the parameter was named `organization_id`, which
reads like ownership and is not. If there is one refactor this codebase wants
next, it is making that distinction structural everywhere rather than
remembered per call site.

---

## D-122 — the bulk importer was the last unscoped write path (Phase 26, server)

The lead that had been open since the Phase 24 sweep: `_resolve_node_path`
walked the content tree with `get_node_by_slug(db, parent_id, slug)` — no tenant
argument anywhere in the function. Every other write path in the module had been
fixed; this one had not, because it did not look like a write path. It is one:
it decides which node a row is written into.

Reproduced, not inferred. A school `org_admin` imports a CSV whose `node_path`
is another school's topic title; the row lands in that topic:

```
import_questions -> {'inserted': 1, 'errors': [], 'total': 1}
questions in A's topic: 1
statement: INJECTED BY B | organization_id: None
```

Two defects stacked in one flow:

1. **the path resolved across tenants** — a `node_path` is words a teacher
   types, so guessing another school's topic name is the whole attack;
2. **the imported question inherited no owner** — the importer builds its own
   `Question(...)` rows rather than calling `create_question`, so it missed
   D-121's stamp. The row was stored as **platform content**: injected into
   another school *and* republished to all of them.

**Fix.**

- `get_node_by_slug` takes `organization_id` and filters on it. `None` means the
  platform tree — which is what platform staff mean, and what every unscoped
  caller was accidentally getting.
- `_resolve_node_path` threads the importing tenant through every segment, so a
  path that touches a node the tenant cannot write resolves to `None` and the
  row is rejected with the existing "create the category/topic tree first"
  error.
- imported questions inherit `organization_id` from the resolved node, matching
  `create_question`.

**A correctness fix fell out of it, and it is not cosmetic.** Sibling slug
uniqueness is per owner — two schools may each have `algebra` under the platform
root, and platform staff create under the platform tree. `create_node`'s
"slug already exists" check and `update_node`'s rename check both used the
unscoped lookup, so a school creating `algebra` could be told the name was taken
by *the platform's* `algebra`, or by another school's, depending on which row
the query returned first. Both now scope to the owner. That also means the
unique index and the application's idea of uniqueness now agree; before, the
database would have allowed what the application refused.

**Discrimination** (reverted to pre-fix):

| test | before | after |
|---|---|---|
| a school cannot import into another school's topic | FAIL | pass |
| an imported question belongs to the importing school | FAIL | pass |
| a school can still import into its own topic | pass | pass |
| platform staff can still import into platform topics | pass | pass |

Four of four, two of each kind — the guards matter as much as the failures here,
because "refuse everything" would pass the first two.

**Verified:** 394 passed on both database shapes (unix socket/trust and
TCP/scram, fresh database), ruff clean.

**Pattern count: twelve.** D-114, D-115, D-116, D-120, D-121, D-122. Six of the
twelve findings in this audit are one mistake: **a tenant filter applied to the
thing that was obviously a query, and not to the thing next to it that was
also a query.** The importer is the clearest case — the same function that had
already been fixed twice elsewhere, sitting two screens below, unfixed, because
its signature did not mention a tenant and so it did not look like it needed one.

---

## D-123 — a guard that catches the mistake instead of the instance (Phase 26)

Six of the twelve findings in this audit were the same mistake: a tenant filter
applied to the query someone was looking at, and not to the one next to it.
Fixing instances does not fix that. The seventh instance would arrive the same
way every previous one did — written by someone who did not know the predicate
meant something narrower than its name.

So the predicate now has a mechanical guard.
`tests/test_tenant_scope_discipline.py` parses `app/` with `ast` and requires
that **in a function whose name says it writes**, every lookup of a content row
passes `writable_by=`:

```
create_, update_, delete_, set_, duplicate_, import_, merge_, archive_,
restore_, publish_, unpublish_, move_, reorder_
```

and rejects, by name, the two shapes that have actually shipped a defect:

- `get_node(db, id, organization_id=...)` — the *read* predicate in a write path
  (D-120, D-121);
- `get_node(db, id, <tenant positionally>)` — the same thing, harder to grep.

It is AST-based, so it needs no database, no fixtures, and no imports: it runs
in 0.4 s and cannot be skipped when the cluster is unavailable.

**It found something on its first run, and then it found something about
itself.** First run, two real hits in `create_node`/`update_node`: the sibling
slug lookups passed `organization_id=`, which after D-122 was *ownership*
wearing the read predicate's name. Fixed by renaming the parameter to
`writable_by` — the semantics were already right, the name was lying, and the
name is what the next reader trusts.

Then the guard's own meta-test failed, and it was right to. My first version
checked **keyword arguments only**. The original D-120 bug passed the tenant
**positionally**:

```python
get_node(db, node_id, getattr(ctx, "organization_id", None))
```

so the guard as written would have declared that exact file clean. A guard whose
only demonstration is a case it happens to catch is not evidence. Both shapes
are now detected, and the meta-test drives the *same* detector function the real
check uses rather than a private copy of the logic — a meta-test with its own
copy proves nothing about the copy that runs.

**Demonstrated against real code, not fixtures:**

| tree | violations reported |
|---|---|
| before D-120 (`8a1c2a6`) | **8** — the five write paths plus the slug lookups |
| before D-122 (`fb2b4d0`) | 2 — the slug lookups D-123 renamed |
| current | 0 |

**Verified:** 403 passed on both database shapes, ruff clean.

**What this guard cannot do, stated so nobody over-trusts it.** It matches on
function-name prefixes, so a write helper called `ensure_node_writable` or
`node_bulk_apply` is invisible to it. It only knows the three lookup helpers in
`SCOPED_LOOKUPS`; a new scoped repository function must be added to that set, or
it is unchecked. It cannot see a query written inline instead of through a
helper. It is a net, not a proof — but the class of defect it covers is the one
that produced half of this audit, and the net is cheap.

---

## D-124 — the single-use guard had two callers out of four (Phase 27, security)

`app/modules/auth/mfa.py` exists because D-101 found that a TOTP code could mint
session after session. Its own docstring states the design rule:

> "Both now go through this module so no path can drift back into accepting a
> spent code. **There is exactly one implementation on purpose: the second copy
> is how the first one gets forgotten.**"

Two paths were migrated: the API challenge and the admin website login. There
were **four** places that verify a TOTP code. `mfa_enable` and `mfa_disable` each
called `pyotp.TOTP(secret).verify(code, valid_window=1)` directly, so
enrolment codes stayed replayable while login codes did not.

Reproduced:

```
setup -> code 535230
mfa_enable(code)   -> "Multi-factor authentication enabled"
mfa_disable(code)  -> "Multi-factor authentication disabled"     <- same digits, same 30s step
```

That is the worst pair to leave open. A code is valid for three 30-second steps
(`valid_window=1`), so an attacker who saw one — over a shoulder during
enrolment, or in a screenshot of the provisioning step, which is precisely the
moment a user is handling their secret on screen — can **switch MFA off** on the
account that was being protected. Disabling MFA is the single operation that
must cost a fresh code.

**Fix.** Both operations go through `mfa_guard.verify_or_raise`. The guard module
now has *all four* callers, which is what its docstring claimed and never had.
The import moved to module scope at the same time, so the two migrated call sites
and the two new ones cannot drift into different import styles.

**Two existing tests had to change, and the reason matters.** `test_mfa_full_cycle`
and `test_mfa_login_step` both enabled MFA with a code and then reused *that same
code* for the login challenge. Under D-101's rule that is already a replay, and
the admin login path already refused it — the tests passed only because they ran
inside one 30-second step and the enrolment path did not claim the step. So the
tests were encoding the bug as expected behaviour. Both now use the next step's
code, which is what a real user does: enrol, then read a fresh code and sign in.

That is worth naming plainly: **the tests were not wrong about the code, they
were wrong about the user.** An assertion that only holds because two operations
happen inside the same time window is a test that will keep passing after the
window logic changes and stop describing anything real.

**Discrimination** (reverted to pre-fix):

| test | before | after |
|---|---|---|
| a code cannot disable what it just enabled | FAIL | pass |
| disabling costs a fresh code (next step still works) | FAIL | pass |
| a code cannot enable twice | FAIL | pass |
| a wrong code is still rejected | pass | pass |

**Verified:** 407 passed on both database shapes, ruff clean.

**Pattern count: thirteen, but the shape is new.** The previous twelve were a
tenant filter applied to one of a pair. This one is *a shared guard applied to
one of a pair* — D-101 built the right abstraction and then migrated half its
callers, and the module's own docstring is what makes that visible as a defect
rather than a gap. When a fix says "there is exactly one implementation on
purpose", the follow-up question is "how many call sites should there be?", and
the answer needs counting, not assuming.

---

## D-125 — counting call sites is mechanical, so make it mechanical (Phase 27)

D-124's finding was not a broken guard. It was a guard with two callers out of
four. That is a question a machine can answer, so
`tests/test_mfa_primitive_discipline.py` now answers it:

- no module outside `modules/auth/mfa.py` may call `pyotp.TOTP(...).verify(` or
  `.at(` — the AST scan names the file and line, and the message points at
  `verify_or_raise`;
- the combined guard call sites in `auth/service.py` and `admin/sessions.py`
  must be at least the number of operations that accept a code (four);
- the guard module's exclusion is asserted to exist, so "it did not fire" cannot
  quietly become "it was excluded".

**Demonstrated against the real pre-fix tree** (`16c8421`): it reports both
offending lines by number —

```
app/modules/auth/service.py:564: 'pyotp.TOTP(secret).verify(code, valid_window=1)'
app/modules/auth/service.py:581: 'pyotp.TOTP(secret).verify(code, valid_window=1)'
```

— and passes now. The scanner has its own meta-test on the exact buggy shape,
because a scanner that has never matched anything is not known to work.

**Verified:** 411 passed on the local database shape, ruff clean.

**Why this one is cheap and therefore worth having.** The rule it enforces is
already written down in the guard's docstring ("exactly one implementation on
purpose"). The defect was that the docstring was *prose* — a claim about call
sites that nobody re-counted after the first two were migrated. A sentence in a
docstring decays; a test does not. Every time this codebase writes "there is
exactly one implementation on purpose", the honest follow-up is either a test or
an admission that it is a hope.

---

## D-126 — the lockout weapon was closed on one route and left open on two (Phase 28, security)

D-098 found that an IP-only login limiter is a **lockout weapon**: five wrong
passwords against someone else's address and the real user's *correct* password
gets a 429. `rate_limit` gained a `subject` argument so a route counts against
the account as well as the address, and the API login adopted it:

```python
login_limiter = rate_limit_dependency("auth_login", limit=5, window_seconds=60,
                                      subject_field="email")
```

Three routes accept credentials. **One** of them was scoped.

| route | before |
|---|---|
| `POST /api/v1/auth/login` | account + IP — correct |
| `POST /admin/login` | **IP only** |
| `POST /api/v1/auth/admin/mfa/challenge` | **IP only** |

Verified, both of them:

- an attacker burns the admin-login budget, then a *different admin behind the
  same address* gets 429 with the correct password — a school computer lab or an
  office NAT is enough;
- five wrong TOTP codes against one `mfa_token` spend the whole bucket, which is
  keyed `rl:auth_mfa:<ip>` and nothing else.

**The fix needed a fix, and that is the part worth recording.** Adding
`subject_field="email"` to the admin login did nothing at all, twice:

1. The dependency parsed the body as **JSON**. The admin login is a form POST, so
   it got no subject — and then quietly fell through to IP-only, which is *the
   defect wearing the costume of the fix*. A limiter that looks scoped and
   behaves unscoped is worse than an unscoped one, because nobody looks again.
2. Switching to `await request.body()` raised `Stream consumed`: when a route
   declares `Form(...)`, FastAPI has already read the body before dependencies
   run. The broad `except Exception` that protects throttling from 500ing turned
   that into `subject=None` — same silent fallback, different cause.

Working version reads `request._form` first (already parsed), then
`await request.body()` for JSON routes, and **logs a warning** if the subject
cannot be read rather than silently degrading to IP-only. That log line is the
actual fix for the class of bug: a degradation that shouts is an incident, one
that whispers is a false green.

**Discrimination** (reverted to pre-fix):

| test | before | after |
|---|---|---|
| a second admin behind the same address is not locked out | FAIL | pass |
| MFA wrong codes count against the account | FAIL | pass |
| an offender is still throttled on their own account | pass | pass |
| the IP is still a loose backstop | pass | pass |

**One test changed after the fix, and the reason matters.** I first asserted that
the *attacked* account could still sign in after eight wrong passwords. It cannot
— and it should not: five wrong passwords are five wrong passwords, and refusing
the sixth is the limit working correctly. The bug was never "the attacked account
is throttled", it was "an unrelated account on the same network pays for it". The
test now names a **bystander** account, which is both the true requirement and a
test that cannot be satisfied by removing the limiter.

**Verified:** 415 passed on both database shapes, ruff clean.

**Pattern count: fourteen, and this one is a pair of pairs.** D-098 fixed one of
three credential routes; D-124 fixed two of four TOTP verifiers. Both are the
same shape as the twelve tenant findings: **a control applied where it was
looked for, not where it was needed.** The general form is worth writing down
because it keeps recurring — when a control is centralised, the audit question is
never "is the control correct" but "how many call sites should there be", and
that number has to be counted from the primitives, not inferred from the ones
that were already migrated.

---

## D-127 — the documented unlock path did not unlock (Phase 29, security)

`SECURITY_REVIEW.md` §5 item 0 says login lockout is by design and that the
usual answer is "an unlock link by verified email", recorded rather than
improvised because it looked like a product decision. Half of that is right. The
lockout is by design; **the recovery was never built**, and building it is not a
product decision — it is the thing that makes the throttle defensible at all.

Verified end to end through the real endpoints:

```
attacker: 6 wrong passwords            -> account budget spent
victim:   POST /auth/password/forgot   -> 200, mail queued
victim:   POST /auth/password/reset    -> 200, password changed
victim:   POST /auth/login             -> 429
```

The owner proves control of the mailbox, sets a new password, and still cannot
sign in — because the limiter's counters are time-based only and nothing tells
them the account was recovered.

**Two consequences, and the second one is the reason this is a defect rather
than a gap in convenience.**

1. The one recovery path the review names does not work.
2. The lockout is a **free, renewable denial of service**. An attacker who knows
   an email address sends five wrong passwords a minute and the owner has no way
   in at all: not with the right password, not by resetting it. The window is 60
   seconds; the cost is five requests.

**Fix.** `ratelimit.clear(subject)` forgets an account's counters, and exactly
one event calls it: a completed password reset. That is the right trigger and
the right scope —

- a completed reset proves control of the mailbox, which is **stronger evidence
  than the password it replaces**, so it should outrank a throttle that exists to
  protect against password guessing;
- it clears **only that account's** keys, so one user's recovery cannot unlock
  another's (tested);
- guessing resumes immediately after, on fresh counters (tested) — this is an
  unlock, not an exemption.

Redis keys are deleted explicitly per known bucket shape rather than by SCAN, so
the reset path stays fast and cannot raise on a cache miss; a failure there logs
and never fails the reset.

**Discrimination** (reverted to pre-fix):

| test | before | after |
|---|---|---|
| a verified reset clears this account's lockout | FAIL | pass |
| a reset does not unlock a **different** account | pass | pass |
| the offender is still throttled after recovery | pass | pass |

**Verified:** 418 passed on both database shapes, ruff clean.

**What is still a product decision, unchanged.** `clear` is called from exactly
one place. A "send me an unlock link without changing my password" flow, a
CAPTCHA after N failures, exponential backoff, and notifying the user that
someone is attacking their account were all open here — **update (D-153):**
backoff and notification shipped in D-147 (`2^fail × 30s`, cap 6h, one owner
email per trip per 4h via `lockout_notify.py`). Still open by choice: the
unlock link (D-127 deliberately kept one exit — the verified reset) and CAPTCHA
(§5: no third-party). What is no longer open is the claim that a locked-
out user has a way back in — they do, and it is tested.

**Pattern count: fifteen.** This one is new in kind: not a control applied to the
wrong scope, but **a documented remedy that was never implemented**, recorded in
a security review as though the design decision covered the implementation.
Writing "the usual answer is X" in a review is not the same as X existing, and a
review is exactly where that distinction gets lost.

---

## D-128 + D-129 — the sweep found two more, and the guard found one by itself

### D-128 — level writes had D-120's defect, one module over

`progress/repositories.get_level(db, level_id, organization_id)` is the **read**
predicate. Three write paths passed the tenant to it and acted on the result:

```
update_level, set_level_status, delete_level
```

Verified through the admin UI: a school's `org_admin` unpublished a **platform
level** (status → `draft`) and then **hard-deleted** it. Those are the graded
levels every school shares — the same defect as D-120, in the module next door,
found nine decisions later.

### D-129 — and so did the reward definitions

Same shape in `gamification/repositories`: `get_badge` / `get_achievement` take
the read predicate, and `update_badge`, `update_achievement`, `delete_definition`
used it. Verified: `POST /admin/badges/<platform id>/delete` → the platform badge
was gone.

### How these were actually found, because it matters

Not by reading the code looking for the pattern. By **two different machines**:

1. **A sweep.** A script listed every function in `repositories.py` whose
   signature accepts a tenant predicate, then every call site that omits it. That
   produced 8 `get_level` call sites and 3 `get_badge`/`get_achievement` ones.
   This is the same technique that found D-116, and it found these in seconds.
2. **The guard, once it was fixed.** D-123's discipline test knew three hardcoded
   helper names, so it never looked at `get_level` — that is the documented
   limitation, and D-128 is what it costs when it bites. The fix was to
   **discover** scoped lookups from the AST instead of listing them: any function
   in a `repositories.py` that accepts `organization_id` or `writable_by` is now
   checked at every write-named call site. The moment that change landed, the
   guard reported `get_badge` and `get_achievement` — functions nobody had told
   it about, in a module nobody was examining.

That is the whole argument for building guards rather than fixing findings. The
guard did not know D-129 existed; it knew the shape, and the shape was there.

**Fix.** `writable_by=` added to `get_level`, `get_badge`, `get_achievement`,
following `get_node`/`get_question`, and the seven write call sites migrated.
Tenants write their own rows; platform staff (no tenant) write platform rows;
the two sets do not overlap.

**Discrimination** (reverted to pre-fix `a3522bb`):

| test | before | after |
|---|---|---|
| a school admin cannot unpublish a platform level | FAIL | pass |
| a school admin cannot delete a platform level | FAIL | pass |
| a school admin cannot delete a platform badge | FAIL | pass |
| a school admin cannot delete a platform achievement | FAIL | pass |
| a school can still manage its own levels | pass | pass |
| a school can still manage its own badges/achievements | pass | pass |

**Verified:** 427 passed on both database shapes, ruff clean.

**Pattern count: seventeen.** D-128 and D-129 are the same defect as D-120 and
D-121 — *visible* used where *mine* was meant — in two modules that had never
been opened. The guard's discovery change is the first thing in this audit that
found a defect without being told where to look, and that is the difference
between the seventeen findings so far and the ones that have not happened yet.

---

## D-130 / D-131 — Content a school creates belongs to that school (and its copies do too)

**Found:** `create_level` (`progress/service.py`) and `_admin_save`
(`gamification/service.py`, behind `create_badge` / `create_achievement`)
constructed the row without `organization_id`. Verified through the admin UI:

```
school org_admin -> POST /admin/levels/new
level.organization_id == None        # platform-wide
```

That is the *fourth* module with this defect — after node (D-120), question
(D-121) and import (D-122). The consequences stack with D-128/D-129: a school's
own level, badge or achievement is stored as platform content, so it appears in
every school's catalogue, and the write paths that D-128/D-129 tightened treat
"platform" as writable by platform staff — but the row is still the school's own
work, and the tenant that made it has silently published it to its competitors.

**D-131** was found by the guard, not by hand. After D-130 the sweep that walks
every constructor of a table with an `organization_id` column was extended to
look through helpers — and it reported one site nobody had looked at:

```
school org_admin -> POST /admin/questions/<id>/duplicate
duplicate.organization_id == None    # platform-wide copy of a school's question
```

`duplicate_question` copied `node_id`, `statement`, `answer`, `options`,
`scoring`, `language` — everything except the column that says whose it is. The
function already refuses to copy a row the caller cannot write, so the source's
owner is the correct owner of the copy.

**Fix.** `create_level` inherits its owner from the node it is attached to (same
shape as D-121); `_admin_save` uses the request tenant; `duplicate_question`
copies `question.organization_id`.

**Guard** (`tests/test_create_ownership.py`, 6 tests). The one that matters is
`test_no_authored_row_is_constructed_without_an_owner`: it parses every file
under `app/` and fails on any constructor of an *authored* model
(`ContentNode`, `Question`, `Level`, `Badge`, `Achievement`) that does not pass
`organization_id`, **including** constructors hidden behind a helper that takes
`model` as a parameter — which is exactly how `_admin_save` escaped the first
version of the sweep. A companion test classifies every table that *has* an
`organization_id` column, so a new tenant-scoped table cannot be silently
skipped: it must be declared authorship or declared-not.

**Discrimination** (reverted to pre-fix `3030fd5`):

| test | before | after |
|---|---|---|
| a level a school creates belongs to that school | FAIL | pass |
| a badge a school creates belongs to that school | FAIL | pass |
| an achievement a school creates belongs to that school | FAIL | pass |
| no authored row is constructed without an owner (sweep) | FAIL, names 6 sites | pass |
| platform staff still create platform content | pass | pass |
| every scoped table has been classified | pass | pass |

**Verified:** 433 passed on both database shapes, ruff clean.

**Pattern count: nineteen.** Two more findings, both the same omission, and the
second one found by a guard written for the first. That is the useful result:
the audit has stopped depending on where I happen to look next.

---

## D-132 / D-133 — The pages showed the platform's content and hid the school's own

**Found:** every write path had been fixed (D-120 … D-131), so a school admin
*could* create content — and then could not see it. The pages built their lists
with no tenant:

```
/admin/levels        repo.list_levels(db)          -> platform levels only
/admin/levels/new    list_all_nodes(db)            -> platform nodes only
/admin/questions/new list_all_nodes(db)            -> platform nodes only
/admin/questions     list_all_nodes(db)            -> platform nodes only
```

Both helpers default `organization_id=None`, and `None` means the platform view.
So omitting the argument was not neutral: it selected a different catalogue.

**The consequence was not cosmetic.** `/admin/questions/new` offered *only*
platform nodes, and D-120 correctly refuses to write a question into platform
content — so posting the form's own first option returned "Node not found". The
school's own node was not in the list at all. Verified as a school org_admin:

```
POST /admin/questions/new  node=<offered platform node>  -> ?error=Node not found
POST /admin/questions/new  node=<own node, pasted>       -> 303 created
form offers own node: False
```

The only route to creating a question was to paste an id the form never showed.

**D-133** surfaced while writing a fixture for D-132. `_validate_unlock_rule`
looked prerequisites up unscoped, so:

```
school org_admin -> POST /admin/levels/new  unlock_mode=prerequisites
                    prereq=<the school's own level>
-> /admin/levels/new?error=Prerequisite level <id> not found
```

Prerequisites are the one relation levels exist for, and they were impossible to
express for any level a school had created. The tenant now flows through both
call sites (`create_level`, `update_level`).

`_newly_unlocked` had the same omission in the service layer: it listed
published levels with no tenant, so a school's level could never be announced as
unlocked, even though the student's own level list (`levels_payload`, D-114) is
tenant-scoped and does show it. The tenant comes from `session.organization_id`.

**Guard** (`tests/test_tenant_scope_discipline.py`, +2 tests). The existing
guard only inspects write functions, which is why this whole class went
unnoticed — the calls were in page handlers. The new
`test_every_catalogue_page_passes_a_tenant` fails any call to `list_all_nodes`
or `list_levels` that omits the tenant, anywhere under `app/`. It found both
remaining sites (`questions_home`'s node map, `_newly_unlocked`) on its first
run, before either had a test.

**Discrimination** (reverted to `5d88e6b`, pre-fix):

| test | before | after |
|---|---|---|
| the levels page lists the school's own levels | FAIL | pass |
| the level form offers the school's own nodes | FAIL | pass |
| the question form offers a node the school can use | FAIL | pass |
| the question list names the node of the school's own question | FAIL | pass |
| `_newly_unlocked` sees the tenant's levels | FAIL | pass |
| a school can make its own level a prerequisite | FAIL | pass |
| every catalogue page passes a tenant (sweep) | FAIL, names 5 sites | pass |
| a tenant admin can still ask for the platform view | pass | pass |
| platform staff still see the platform tree | pass | pass |
| a school cannot make another school's level a prerequisite | pass | pass |

The last three are the guard against over-correction: `?scope=platform` still
narrows to platform, platform staff are unchanged, and widening the prerequisite
lookup did not widen it to other tenants.

**Verified:** 444 passed on both database shapes, ruff clean.

**Pattern count: twenty-two.** The read side of the same defect. Worth noting
where it came from: not from reading more code, but from writing a fixture that
tried to *use* the feature and could not. The tests are now the instrument.

---

## D-134 — Every school could read every other school's questions, with the answer key

**Found** by following D-132/D-133 into the learner-facing API rather than the
admin pages. `node_questions` scopes the *node*:

```python
node = ...where(ContentNode.id == nid, ..., _visible_to(org_id))
```

and then selects the questions inside it with nothing:

```python
select(Question).where(Question.node_id == nid, Question.status == "published", ...)
```

A public platform node is the normal case — the seeded curriculum every school
shares — so **the node that is visible to everyone is a doorway into the private
questions every school put inside it.** Verified with a real API session:

```
student in school A (no membership of B)
GET /api/v1/math/nodes/<public platform node>/questions
-> 200 [{"statement": "ORG-B SECRET ...", "answer": {"option_keys": ["A"]}, ...}]
```

The payload carries `answer`. This is not only a content leak — it is the answer
key of a competitor's paid material.

**Two more layers of the same hole:**

- `published_questions_in` (progress/repositories.py) builds a practice session's
  candidate pool with no tenant, so a session on the same public node draws from
  other schools' questions.
- `answer_question` selects the question by id with no tenant. Once an id is read
  from layer one, it can be submitted. Verified end-to-end before the fix:

```
POST /api/v1/progress/sessions       {"mode":"free","node_id":<public>}  -> 201
POST /api/v1/progress/sessions/<id>/answer  {"question_id": <B's id>}   -> 200 accepted
```

So the leak composed into cross-tenant scoring, not just disclosure.

**Fix.** The D-080 read predicate (`organization_id IS NULL OR = org`) applied at
all three layers: `_question_visible_to()` in the content API,
`published_questions_in(..., organization_id=)` in the progress repository, and
`_question_readable_by(session.organization_id)` in `answer_question`.

**Tests** (`tests/test_question_visibility.py`, 8). The last one is a sweep: any
`select(Question)` outside a repository or the admin router that carries no
tenant predicate — inline or through one of the named predicate helpers — fails.

**Discrimination** (reverted to pre-fix `af431a5`):

| test | before | after |
|---|---|---|
| a school cannot read another school's questions | FAIL (leaked) | pass |
| a school cannot answer another school's question | FAIL (200 accepted) | pass |
| a practice session does not draw from other schools' questions | FAIL | pass |
| `published_questions_in` keeps the platform view by default | FAIL | pass |
| `select(Question)` sweep | FAIL, names 2 sites | pass |
| a school still sees platform questions | pass | pass |
| a school sees its own questions in the same node | pass | pass |
| fixtures really create tenant-owned questions | pass | pass |

The three passing guards are the over-correction check: the shared curriculum
stays visible, a school's own questions stay readable and answerable.

**Verified:** 452 passed on both database shapes, ruff clean.

**Pattern count: twenty-three.** This is the highest-severity finding of the
audit so far. It is also the clearest illustration of why the earlier fixes were
not enough on their own: D-121 fixed the admin pages and left the learner path,
which is the one that hands out answers.

---

## D-135 — `users.view` and `org.manage` are tenant permissions; the pages treated them as platform ones

**Found** by generalising D-134's sweep from `Question` to every model with an
`organization_id` column. The three hits were `User` and `Organization`, and
following them produced the largest cross-tenant surface in the audit.

The mechanism is one sentence: `require_admin_permission("users.view")` asks
whether the caller holds the permission **somewhere**. It does not ask *where*.
The seeded roles map it as:

```python
"org_owner":  ["users.view", "users.manage", "content.manage", "analytics.view", "org.manage"],
"org_admin":  ["users.view", "content.manage", "analytics.view"],
"teacher":    ["users.view", "content.manage"],
```

So a school admin holds `users.view` and a school owner holds `users.manage` and
`org.manage` — and every page behind those permissions queried the whole product.
Verified as a plain school owner/admin, no platform role:

```
GET  /admin/users                                  -> 200, other schools' emails + names
GET  /admin/users?q=<their email>                  -> their row
GET  /admin/users/<other school's user>            -> 200
POST /admin/users/<other school's user>/suspend    -> 303, status = suspended
GET  /admin/                                        -> dashboard "recent users" is product-wide
GET  /admin/orgs                                   -> 200, every school's name + member count
POST /admin/orgs                                   -> 303, created a brand-new organization
```

The suspend is the sharp end: it also calls `revoke_all_for_user`, so a school
owner could end every session of any account in the product. That is a
cross-tenant denial of service, not just disclosure.

`/admin/orgs/<id>` and the org write routes have carried `_assert_acting_org`
since D-107 — the check existed, it had simply never been applied to the *list*,
or to the user surface, which lives in a different module.

**Fix.** A new `app/modules/admin/scope.py` answers the second question:

- `visible_user_ids(db, org)` — user ids sharing a tenant with the caller, or
  `None` for platform staff.
- `visible_org_ids(db, org)` — exactly the caller's own organization, or `None`.
- `POST /admin/orgs` is platform-only: creating an organization is not "editing
  my tenant", it is adding a tenant.

`None` means "no filter" everywhere, matching the repositories' existing
`organization_id is None` convention, so an empty tenant cannot be mistaken for a
silent privilege drop.

`visible_user_ids` reads **both** `User.organization_id` and `OrgMember`: they are
written at different times (account creation vs joining) and a filter on one of
them hides colleagues from their own admin. That is the failure mode that makes
people stop trusting the page, and the tests caught it: the first version used
`OrgMember` only and a colleague created by the fixture was invisible.

**Tests** (`tests/test_user_org_scope.py`, 11). Includes a sweep that fails any
`select(User)` / `select(Organization)` outside a repository, the scope helper and
the acting-org check that carries no scope.

**Discrimination** (reverted to the merge commit `0c52e0c`):

| test | before | after |
|---|---|---|
| users page does not list another school's users | FAIL | pass |
| user search cannot find another school's user | FAIL | pass |
| dashboard does not show another school's users | FAIL | pass |
| user detail is 404 for another school's user | FAIL (200) | pass |
| a tenant owner cannot suspend another school's user | FAIL (suspended) | pass |
| orgs page does not list other schools | FAIL | pass |
| a tenant owner cannot create an organization | FAIL (created) | pass |
| no admin page queries users/orgs without a scope (sweep) | FAIL, 4 sites | pass |
| a school admin still sees its own users | pass | pass |
| platform staff still see everything | pass | pass |
| `visible_user_ids` is exactly my tenant's | pass | pass |

**Verified:** 463 passed on both database shapes, ruff clean.

**Pattern count: twenty-four.** The generalised sweep is what found this — the
same instrument that found D-129 and D-131, pointed at a different model. The
audit's own tools are now doing the finding, which is the only way the list stops
depending on my attention.

---

## D-136 — A school's badge was granted to every student on the platform

**Found** by running D-134's sweep over the reward models. Two defects, and the
second is the serious one.

**1. `/admin/badges` listed every school's definitions.** `list_badges` and
`list_achievements` took no tenant, and `badges_home` called them bare — the same
omission as D-132, in the module one directory over.

**2. `evaluate_rewards` granted them to everyone.** This is the grant engine that
runs after every completed practice session:

```python
for badge in repo.list_badges(db, status="published"):   # no tenant
    if evaluate_condition(badge.condition, ...):
        db.add(UserBadge(user_id=user_id, badge_id=badge.id))
```

Reward definitions are tenant-owned (D-130 established that — a school's badge
belongs to the school). So a badge published by school B was evaluated against
**every student in the product**, and granted to each one whose condition matched.
Verified:

```
school B publishes badge "streak1-…"  condition: streak_days >= 1
student of school A has a 1-day streak
evaluate_rewards(...) -> granted: ["badge:streak1-…", ...]
A student HOLDS school B's badge: True
```

This is not disclosure. It is one tenant's configuration being applied to another
tenant's users: A's students carry B's rewards on their profiles, B can see its
own badge attached to students it has never had, and — the other direction — a
badly-written badge (`xp_total >= 0`) minted by any one school fires for everybody.

**Fix.** `list_badges(..., organization_id=)` and `list_achievements(...)` use the
D-080 read predicate (platform or mine). `evaluate_rewards` takes the tenant and
`complete_session` passes `session.organization_id` — the same source D-132 used
for `_newly_unlocked`, because a session already records the tenant the practice
happened in.

**Tests** (`tests/test_reward_visibility.py`, 5), including a sweep that fails any
`list_badges` / `list_achievements` call with no tenant.

**Discrimination** (reverted to the merge commit `d5eb169`):

| test | before | after |
|---|---|---|
| badges page does not list another school's badges | FAIL | pass |
| awarded badges do not cross tenants | FAIL (granted) | pass |
| a student still gets their own school's badges | FAIL | pass |
| no reward query lists definitions without a tenant (sweep) | FAIL, 4 sites | pass |
| platform rewards still apply to everyone | pass | pass |

**Verified:** 468 passed on both database shapes, ruff clean.

**Pattern count: twenty-five.** Worth naming what this one adds to the pattern:
the previous twenty-four were reads that showed the wrong rows to the wrong
person. This is a read that *changed state* — the query decided what to grant,
so a missing tenant filter wrote cross-tenant data. The lesson from the whole
series is not "add organization_id to queries" but "a query with a missing
predicate is a write whenever its result is used to create something".

---

## D-137 — The level form's topic was never checked, and "not yours" means "everyone"

**Where.** `app/modules/progress/service.py` — `create_level`, `update_level`.
Reachable from `/admin/levels/new` and `POST /admin/levels/<id>` (both
`content.manage`, which `org_admin`, `org_owner` and `teacher` hold).

**Reproduced.** As `org_admin` of school A, straight through the admin UI:

```
POST /admin/levels/new  node_id=<a PLATFORM topic>     -> 303, saved
level.organization_id == None                          # platform-wide

POST /admin/levels/new  node_id=<school B's topic>     -> 303, saved
level.organization_id == None                          # platform-wide

school B's own /admin/levels page lists it:            True

POST /admin/levels/<A's own level>  node_id=<B's topic> -> 303 saved
level.node_id == school B's topic                      # moved cross-tenant

POST /admin/levels/<A's own level>  node_id=<random>    -> 500 IntegrityError
```

**Why.** D-130 made a level inherit its owner from its node:

```python
owner_org = None
node = get_node(db, node_id, writable_by=getattr(ctx, "organization_id", None))
if node is not None:
    owner_org = node.organization_id
```

Every word of that is right except the `if`. A node the caller may not write
resolves to `None`, and the code then carries on with `owner_org = None`. In
this schema `None` is not "unknown" and it is not "nobody" — it is **platform**,
which is the *widest* bucket there is. The one value that means "no owner" is
the one value that means "everybody".

So a school admin could take any node id they could *see* — a platform topic is
the normal case, since the shared curriculum is what a school edits levels
against — and the level landed in the shared curriculum under a name they chose.
That is not a disclosure bug or a permission bug; it is a **write into another
tenant's catalogue**. School B's own levels page then listed it:

```
school B sees school A's minted level: True
```

and the level is not editable by the school that created it, because the write
predicate correctly refuses a platform row. The school sees a level in its list,
cannot open it for editing, cannot delete it, and cannot ask anyone to remove it
except a platform admin. An unvalidated foreign key is a publish.

`update_level` had the same value with none of the excuse: it did not resolve
the topic *at all*.

```python
level.node_id = node_id      # straight from the form to the row
```

D-120 fixed exactly this for nodes, D-121 for questions, and nobody re-checked
the module that hangs levels off those nodes. It is the fifth occurrence of the
shape (D-120, D-121, D-130, D-131, D-137).

**Fix.** Ask the ownership question before the write, and refuse — never fall
through to a default:

```python
node = None
if node_id is not None:
    node = get_node(db, node_id, writable_by=getattr(ctx, "organization_id", None))
    if node is None:
        raise AppError(404, "not_found", "Topic not found")
owner_org = node.organization_id if node is not None else None
```

and in `update_level`, the same resolution for the target topic. **404, not
403**, for the reason used everywhere else here: a 403 would confirm that the id
belongs to a real node.

**Tests** (`tests/test_level_node_scope.py`, 10). The three create attacks
(platform topic, another school's topic, a non-existent topic), the consequence
stated directly (another school does not see the minted level), the two update
defects (cross-tenant move refused; dangling id is a form error, not a 500), and
four over-correction guards: the school's own topic still works, a level can
still be moved between its own school's topics, platform staff still create on
platform topics, and a coverage guard over every admin handler that reads a
content-node id from the request — so a sixth call site fails here.

**Discrimination** (reverted to `bc710f9`, the D-136 merge base):

| test | before | after |
|---|---|---|
| a level cannot be created against a platform topic | FAIL (row created, `org=None`) | pass |
| a level cannot be created against another school's topic | FAIL (row created) | pass |
| a level cannot be created against a topic that does not exist | FAIL (row created) | pass |
| a minted level is not visible to another school | FAIL (listed) | pass |
| an existing level cannot be moved to another school's topic | FAIL (moved) | pass |
| updating with a missing topic is a form error not a 500 | FAIL (500) | pass |
| the 4 guards (own topic, own-topic move, platform create, coverage) | pass | pass |

**A guard that was tried and thrown away.** The obvious sweep — "find functions
that write a `node_id` without calling a resolver" — does not work, and it is
worth recording why, because it is the same trap as the D-136 sweep. The broken
`create_level` *does* call `get_node`; it just uses the answer for the *owner*
and not for the *pointer*. So "does this function mention a resolver" is
satisfied by the vulnerable code, and the sweep passes it. That was measured,
not assumed: the first version reported zero offenders against the pre-fix
source. A static check here can only answer "is a resolver nearby", which is
exactly the question that was already true. What replaced it is behavioural: one
test per input channel, plus a coverage assertion over the handler set so the
table cannot silently fall behind the routes.

**Verified:** 480 passed on both database shapes; `ruff check app tests` clean.

**Pattern count: twenty-six.** What this one adds: the previous twenty-five were
about *which rows a query returns*. This is about what a **NULL means**. The
codebase uses `organization_id IS NULL` to mean platform, deliberately and
consistently — that is why every read sweep works. The same convention makes
"the lookup failed" and "this belongs to everyone" the same value, so any
`if x is not None:` that guards an owner assignment is a privilege decision
written as a null check. The rule to carry forward: when a missing owner is a
*valid* value with the broadest meaning, a failed lookup must raise, never fall
through.

---

## D-138 — the verification link redeemed itself on the first GET

**Where.** `app/modules/site/auth_pages.py` — the `GET /verify-email` handler.

**What the product already did.** All three links this system emails are
single-use tokens. Two of them answer the first request without spending the
token:

```
GET  /reset-password?token=...   renders a form;  POST /reset-password  spends it
GET  /invite?token=...           renders "Join <school>?"; POST /invite spends it
GET  /verify-email?token=...     spent the token and verified the account
```

**Why the third one matters.** Mail-security gateways, sandboxing engines and
chat link previews fetch the URLs in an arriving message *before* the recipient
opens it, to decide whether the destination is safe. Microsoft Defender for
Office 365 Safe Links, Proofpoint, Mimecast and Gmail's link checks all do this.
A single-use token redeemed by GET is therefore spent by the scanner, and the
person's own click is told:

```
"This verification link is invalid or expired"
```

Support sees a working email and a broken link; the log shows two GETs, the first
from an address nobody recognises.

**Severity: low-to-medium, functional with a privacy side-effect — not an
escalation.** The consequences are bounded:

- `POST /api/v1/auth/resend-verification` exists and issues a fresh token;
- login refuses an unverified account with a clear message rather than letting
  it in, so nothing is *bypassed* by the account being marked verified;
- but the verified state does transition on a request the account owner did not
  make, delivery infrastructure observed control of the link, and the human who
  was asked to confirm their address never gets to.

Note who gets hit: only people behind a scanning gateway — company and school
mailboxes, which is exactly this product's customer base.

**Fix.** The GET renders a confirmation page and touches nothing; the POST
redeems. A scanner that fetches URLs does not submit forms, so the token
survives until a person presses the button. This is `/reset-password` and
`/invite`'s shape, adopted rather than invented.

**Tests** (`tests/test_email_link_prefetch.py`, 9): the GET does not spend the
token; two GETs do not; the page offers a form carrying the token; the POST
verifies exactly once; replay fails; a wrong token verifies nothing; a missing
token is a 400 on both methods; and a sweep over all three emailed-link
endpoints that fails any GET which *calls* a state-changing function.

**Discrimination** (app file reverted to `33ef0d1`, tests kept): **8 failed, 1
passed**. The one that passed is the over-correction guard.

**A guard that was written twice.** The first sweep matched text
(`"verify_email(" in body`), and it flagged the *fixed* handler because its
docstring names the function it no longer calls. That is D-136's lesson a third
time: a text search is not a detector. The replacement walks the AST for `Call`
nodes whose function name is one of the state-changing four, so a docstring
cannot be mistaken for a call — and the meta-test asserts *both* directions,
that a real call is caught and that a mention is not.

**Pattern count: twenty-seven.** This is the third finding where a control was
correct and under-applied (D-098 → three credential routes, D-124 → four TOTP
verifiers, D-126 → three credential routes, now three emailed links). The audit
question is never "is this endpoint safe" but "which endpoints should obey this
rule, and is the set complete".

---

## D-139 — a test that depended on which day of the week it ran

**Where.** `backend/tests/test_gamification.py::test_streaks_update_on_session_completion`.

**What happened.** After the D-138 work, a full-suite run went red on exactly one
test — which no change of mine touched. The failing assertion:

```python
streak.last_activity_date = today - timedelta(days=10)
...
assert streak.current_weekly == 1
```

`current_weekly` is an ISO-week counter. `today - 10` crosses **two** week
boundaries when `today` is Mon, Tue or Wed, and **one** when it is Thu–Sun. So
the expected value is 3 on four days out of seven and 1 on the other three.

**My first diagnosis was wrong, and the way it was wrong is the interesting
part.** I assumed the production rule was buggy — comparing the last activity
against the single day `today - 7` looked like it only matched one weekday —
wrote a fix, and wrote tests asserting, among other things, that a 10-day gap
must *reset*. Those tests then failed against my own fix, which is what forced
me to check the premise instead of the implementation:

```
pairs where old expression and exact ISO-week comparison disagree: 0 of 64,605
```

Across three years and every gap from 1 to 59 days, the existing rule and the
exact "are these consecutive ISO weeks" rule agree **everywhere**. `today - 7`
is always in the previous ISO week — the only days that break it are the ones
where this codebase's stored `last_activity_date` can never be. The production
rule was correct; my fix was reverted.

The real defect was in the test. Its assertion had been green because the suite
last ran on a Wednesday, and it fails on **208 of 364 days** (Thu/Fri/Sat/Sun).
It would have gone red on someone else's PR, on a Thursday, and looked like
their fault.

**Fixed** by deriving the expectation from the calendar instead of hardcoding it:

```python
weeks_crossed = _iso_weeks_between(gap_start, today)
expected_weekly = 1 if weeks_crossed >= 2 else 3
```

**Verified:** 489 passed. Replaying the fixed assertion over all 364 days gives a
consistent answer every day; the old assertion fails on 208 of them.

**What to carry forward.** A test that depends on wall-clock date is not a test,
it is a coin that comes up heads most weeks. Both tests and features should take
"today" as a parameter or derive the expectation from the calendar. And the
corollary, which cost an hour here: when a test fails and you think you have
found the product bug, check that the *assertion* is right before checking the
implementation — the fix that made my tests pass would have broken a correct
streak rule for every user.

---

## D-140 — on the role production is configured to use, nobody could sign in (fixed)

> **This entry was rewritten after the first fix shipped.** The original report
> stopped at "login does not work". Measurement after the fix showed login was
> only half of it: the request *after* the login failed too, so the defect is
> corrected here rather than appended to. `e2ca176` (PR #28) contains the
> narrower version of this entry; extend that PR, do not open a second one.

**Severity: high (availability).** Not a leak, and not a bypass — an outage that
no test in the suite could see, in the one configuration the deployment guard
requires.

**The mechanism.** `users` is one of the twelve tables under RLS:

```sql
USING (
    organization_id IS NULL
    OR organization_id = NULLIF(current_setting('app.organization_id', true), '')::uuid
)
```

Before authentication there is no tenant, so the GUC is unset, so the policy
reduces to `organization_id IS NULL` — platform rows only. Every member of every
school has an `organization_id`. Both login flows begin with:

```python
user = repo.get_user_by_email(db, data["email"])     # service.login
user = repo.get_user_by_email(db, data["email"])     # service.admin_login
```

which returned `None` for every real user.

**Measured** with the suite's own harness (`mathtricks_app`, `NOSUPERUSER
NOBYPASSRLS` — the role D-087's startup guard demands and
`scripts/grant-app-role.sql` creates), rebinding every `SessionLocal`, granting
DML on **all** tables the way `grant-app-role.sql` does, and going through the
real endpoints. The population locked out is everyone in *any* organization —
admins and school students alike. An account with `organization_id IS NULL` still
signed in, which is what made the defect look selective at first.

| request | superuser connection | NOBYPASSRLS connection |
|---|---|---|
| `POST /admin/login`, valid email + password | `303` → dashboard | **`401`** |
| `POST /api/v1/auth/login`, valid email + password | `200` | **`401`** |
| `select count(*) from users where email = :e`, no GUC | `1` | **`0`** |
| same, with `app.organization_id` bound | `1` | `1` |

The row exists and is visible the moment a tenant is bound, so nothing but the
missing GUC stands between login and the row.

**Why it has never been seen.** The suite connects as `postgres`, which is
superuser and bypasses RLS — the exact false confidence D-079 and D-087 were
written about. `assert_rls_is_effective` refuses to boot in production on that
role, so production runs as `mathtricks_app`, and production is where the first
request would fail.

### The decision: option 2, a marked pre-authentication window

Three shapes were on the table:

1. a narrow `SECURITY DEFINER` function for the identity lookup;
2. a marked, tightly-scoped bypass window used only by the pre-auth paths;
3. moving the identity columns onto a table that is not tenant-owned.

**Chosen: (2).** (1) adds a trusted code path inside the database — a function
with more privilege than the caller is a new security surface that has to be
reviewed as carefully as the policy itself, and it hides the widening from the
Python that a reviewer reads. (3) is the better *model* — a user's identity is
not owned by a school — but it is a migration over the table everything else
references, which is not a change to make in a hardening pass on the same week
the thing is on fire. (2) keeps the widening in one named Python construct, in
the schema the policies already live in, and can be seen by grep.

```python
# app/db/rls.py
IDENTITY_GUC = "app.identity_unbound"

@contextmanager
def identity_scope(db: Session): ...
```

```sql
-- migration 0016
organization_id IS NULL
OR organization_id = <GUC>
OR current_setting('app.identity_unbound', true) = 'on'
```

The name changed during the fix, and the rename is the finding. It was
`preauth_scope` / `app.is_preauth` while the concept was "the login form". It is
not: **resolving who is calling happens strictly before a tenant can be bound,
for every request, not only for the first one.** The row that says which tenant
to bind is one of the rows the policy hides, so `get_current_user`,
`resolve_admin_session` and `resolve_organization` are all inside the same
window. `preauth` described a moment; `identity_unbound` describes a state, and
the wrong name is what let the first fix look complete.

`is_local => true` means the setting dies with the transaction, so a pooled
connection cannot carry it into the next request. The scope re-arms itself on
`after_begin` because **login commits half-way through** (`_issue_tokens` writes
the refresh token and commits, then serialises the user), and a
transaction-scoped setting that is not reinstalled on the new transaction leaves
the next read — the one that re-validates the loaded `User` — back under the
narrowed policy, which answers `ObjectDeletedError` rather than a login.

**Scope: three tables, not one.** Widening `users` alone fixed the lookup and
still answered `401`. A login has to answer two more questions before it can
issue a token, and both are tenant reads:

```python
repo.get_admin_role_keys(db, user.id)    # -> user_roles   "may this account sign in here?"
repo.get_user_organizations(db, user.id) # -> org_members  "which tenants may it open?"
```

So `0016` widens `users`, `user_roles` and `org_members` — the minimum a login
must read before it knows which tenant it is acting in — and nothing else. Every
other tenant table keeps the original policy unchanged, and even these three are
unchanged outside `preauth_scope`.

**Seventeen call sites**, in seven modules, all of them identity resolution:
`login`, `admin_login`, `verify_email`, `resend_verification`,
`forgot_password`, `reset_password`, `google_login`, `register` (an
email-uniqueness check is a cross-tenant read by definition) and the admin **UI**
login in `admin/router.py`; `get_current_user` and `resolve_organization` in
`auth/deps.py`; `resolve_admin_session` and `resolve_admin_tenant` in the admin
module; and the invitation page plus the two `orgs/service` helpers it needs. A
static test
(`test_the_identity_exemption_is_confined_to_identity_resolution`) fails if that
list grows or moves outside those seven modules, so widening the exemption is a
decision someone makes on purpose rather than an import that looks convenient.

### The half the first report missed

With login fixed and nothing else, on the `NOBYPASSRLS` role:

```
POST /admin/login                      303   (fixed)
GET  /admin/                           303   -> back to /admin/login
POST /api/v1/auth/login                200   (fixed)
GET  /api/v1/auth/me                   401   "Invalid or expired token"
```

Login succeeded and the product was still unusable — worse than before, because
it looked fixed. Three separate causes, found one at a time:

1. `get_current_user` / `resolve_admin_session` load the `User` **before** any
   tenant is known, so they 401'd every authenticated request.
2. `get_user_organizations` ("which tenants may this account open") is a
   `user_roles` read that happens **before** the tenant is bound, so it answered
   `[]` and every school member resolved to the *platform* view — the one tenant
   they are not a member of. The symptom is a silent permission drop, not an
   error: `/admin/` answered 403 "Insufficient permissions" to an `org_admin`
   who holds `content.manage`.
3. The admin dependency checked the permission with the tenant in hand but never
   **bound** it (`set_tenant`), while every admin page opens its own
   `SessionLocal()`. So the gate read the tenant's grant and the page read
   platform rows — a 200 with an empty list instead of an error, which is the
   failure mode RLS's docstring claims cannot happen.

After all four: the whole admin surface answers 200 for a school admin
(`/admin/`, `/admin/users`, `/admin/content`, `/admin/questions`, `/admin/levels`,
`/admin/badges`), with 403 only on the pages whose permission is genuinely
platform-only (`/admin/roles`, `/admin/audit`, `/admin/settings`,
`/admin/orgs`, `/admin/pages`), and a student's `/api/v1/auth/me` returns their
`student` role rather than an empty list.

**Discrimination.** Reverting `app/` to `e2ca176` with the tests kept: **6 of 8
failed**. The two that passed are login itself, which 401s at the earlier step.

**The second defect hiding behind the first.** `POST /admin/login` is *not*
`auth.service.admin_login`. It is a separate handler in
`app/modules/admin/router.py`, with its own lookup, its own role check and its
own session issuing. Patching the service fixed the API and left the form that a
customer actually uses answering `401` — found only because the test drives the
form. Two implementations of one security decision is its own finding; they now
have the same window and the same tests.

### A fourth face: the invitation link

Found while checking what else runs with no tenant, and confirmed on the role
before the fix:

| request | before | after |
|---|---|---|
| `GET /invite?token=<valid>` | **`400` "invalid or has expired"** | `200`, states org and role |
| `POST /invite`, correct password | wrong-password message, `as .` | `200` "You have joined" |
| `POST /invite`, replay | — | `400`, still single-use |

The invitee follows the link from their mail with no session, so the landing
page's reads (token, pending membership, org) are all identity reads, and all
three are tenant-scoped rows. The failure text is the damaging part: it told a
real invitee their valid link had expired, and the retry re-rendered as *"You
have been invited as ."* — a blank org and role, which is D-103's consent defect
(the page must say what you are agreeing to) arriving by a different route. Both
now run inside the same window, acceptance in one transaction with the reads
that justify it.

### Correction: the "companion role" was never needed

Earlier in this entry — and in the first version of the PR — I recorded the
un-scoped companion role that `app/db/rls.py`'s docstring describes as *still
open*, and said the email-outbox drain needed it. That was inferred from the
docstring rather than measured. Measured, on the deployed role:

```
outbox.drain()  ->  {'sent': 1, 'failed': 0, 'skipped': 0, 'recovered': 0}
write_audit()   ->  OK
```

Both work. `email_outbox` and `audit_log` are not tenant-owned — no
`organization_id`, not in `TENANT_TABLES`, so no policy applies — and migrations
run as the owner, which bypasses RLS by design. The docstring's claim described
redundancy nobody needed. The only genuinely exposed population was identity
resolution, which `identity_scope` now covers.

This is the same lesson as the pattern below, one level down: I read prose about
the system and treated it as a measurement of the system. The docstring was
wrong in a way that made the *done* part look undone, and it cost a "still open"
claim in a merged PR.

**Tests** (`tests/test_login_under_rls.py`, 10): two mechanism facts at the SQL
level, the admin UI login, the API admin login, a school student's login, the
admin session surviving the next request, a student's token working on
`/auth/me` **with** the tenant-scoped role visible, the invitation landing page,
acceptance of the invitation (including that a wrong password still describes
what is being accepted, and that the token stays single-use), the same
credentials succeeding with RLS bypassed (so a failure is a fixture bug, not a
policy bug), and the static call-site guard.

**Four wrong turns worth recording,** because all were mine and each produced a
confidently wrong measurement or a false "fixed":

- rebinding `app.db.session.SessionLocal` changed nothing: ten modules import it
  *by name*, so the probe "proved" the admin pages worked under RLS while the app
  was still using the superuser session. Rebind every loaded module, or the
  measurement is of the wrong object.
- a `pytest.mark.xfail` test that asserts the *broken* behaviour XPASSes (and
  strict mode turns that into a failure), because the assertion passes. An xfail
  test has to assert the **desired** behaviour; then it fails today and passes
  when fixed, which is the signal you want.
- `mathtricks_app` in `tests/test_rls.py` is granted DML on the **twelve tenant
  tables only** (correct for RLS tests), while production grants it on **all**
  tables. Running login through the narrower harness produced `permission denied
  for table roles` — a **500 that was the harness, not the product** — and it was
  reported before being checked. With production-matching grants the student case
  is a `401`. Lesson: when the thing under test is "does this role have the
  access it needs", the harness's own grants are part of the measurement.
- **`ObjectDeletedError` looked like a policy problem and was a transaction
  one.** After the lookup started working, login raised "Instance has been
  deleted" on a row that demonstrably existed. The first two fixes — wrapping
  the whole login body, then snapshotting fields — were guesses. The traceback
  was in `deps.user_out` *after* `_issue_tokens` had committed: the commit ended
  the transaction, `is_local` therefore dropped the GUC, and the attribute
  reload that `user_out` triggers ran under the narrowed policy and found
  nothing. Read where the stack says the reload happens before theorising about
  the policy; and remember that a transaction-scoped setting is re-armed per
  transaction, not "held" by the `with` block.

**Pattern count: twenty-eight.** `app/db/rls.py`'s docstring described, in the
present tense, a companion role for "the email outbox drain, migrations, audits
and the admin login" — and no such role, engine or setting existed anywhere in
`app/`. The prose was written when the design was decided and read afterwards as
if it described the deployment. That is a distinct pattern from the
correct-and-under-applied one (D-138, twenty-seven): there, the control worked
and was missing from some call sites; here, the documentation asserted an
architecture that was never built, and the assumption it created is what hid the
defect. The check is cheap: any docstring that says a component "runs under X"
should be greppable to an X.

**And the same pattern bit me, in the other direction.** I read that sentence,
concluded a companion role was needed, and wrote "still open" into a merged PR —
without measuring whether the outbox drain was actually blocked. It was not: the
drain and the audit writer both run fine on the RLS role, because their tables
are not tenant-owned. So the docstring was wrong twice over — it described a
component that did not exist, and it implied a failure mode that also did not
exist. Two lessons, both cheap: prose about a system is not a measurement of it,
and a "still open" claim needs the same evidence as a "fixed" one.

---

## D-141 — `REQUIRE_ADMIN_MFA` guarded one of the two admin logins (fixed)

**Severity: high (authentication).** With the setting on, a `platform_admin` who
had never enrolled in MFA could still sign in through the admin UI.

```
POST /api/v1/auth/admin/login   ->  403 mfa_required     correct
POST /admin/login              ->  303 -> /admin/       the hole
GET  /admin/                   ->  200, cookie set
```

The admin UI reaches `settings.manage`, `secrets.manage` and
`feature_flags.manage` — the reason the setting exists is to protect *that*
surface — and because the two logins disagreed, an operator who flipped the flag
and checked the API would have concluded it worked.

**Cause: two expressions of one policy.** `auth.service.admin_login` asks
"enrolled **or** required". `admin/router.login_submit` asked "enrolled" only. This
is the third time in Phase 35 that a security decision had two implementations in
the same module tree (the admin login appeared in D-140 for the same reason), and
the pattern is worth naming: **a policy is not implemented until every entry point
in the surface asks the same question.** The grep that finds them is the entry
points, not the function names.

**A second defect behind it.** Refusing an un-enrolled admin leaves nothing to
challenge them with: a pending MFA token points at an account with no secret, so
`verify_mfa_and_issue` would reject every code. The old page would have offered
the box anyway — an offer that cannot complete. It now states the refusal, says
how to enrol, and withholds the box.

**Fixed** by making the UI gate the same expression as the service's, plus a
template branch for "required but not enrolled".

**Tests** (`tests/test_admin_mfa_gate.py`, 4): the UI refusal; the assertion that
matters — *no session is issued*, measured by the dashboard answering `303`
rather than by the login's status code, because a 200 with a `Set-Cookie` is
exactly the bug; the API door pinned; and an over-correction guard that an
enrolled admin still gets the box and can finish the second step. Removing the
fix fails exactly the two defect tests.

**Pattern count: twenty-nine.** Two implementations of one policy, discovered
after D-140 had already fixed the *same* handler for a *different* reason. The
lesson of D-140 was "name the window"; the lesson here is that fixing a shared
symptom in one implementation does not fix the other, and the only way to know
there is another one is to enumerate the entry points.

---

## D-142 — the MFA endpoints existed and nothing could reach them (fixed)

**Severity: medium-high (functional).** Not a bypass — a dead end that made a
security control unusable.

D-141 made the admin UI honour `REQUIRE_ADMIN_MFA`. That exposed the next
problem: the setting refuses unenrolled admins, and there was no page to enrol
on. The refusal told them to enable MFA; `/admin/mfa` did not exist:

```
REQUIRE_ADMIN_MFA=true, admin without MFA
  POST /admin/login   ->  "you must enable multi-factor authentication first"
  GET  /admin/mfa     ->  404
  /api/v1/auth/admin/mfa/{setup,enable,disable}   routes exist since Phase 4,
                                                  no template has ever called them
```

So the deployment item could not be carried out **from the product at all**. An
operator who flipped the setting locked every admin out of the surface that
changes settings, rotates secrets and flips flags.

**Fixed** with `/admin/mfa` in the sidebar: enrol (setup key + `otpauth` URI,
shown once), confirm with a real code, turn off. Every dangerous transition is
behind a code — including a *fresh* one, because D-101/D-124 make codes
single-use.

**A defect inside the fix.** `mfa_setup` overwrote any existing secret and set
`mfa_enabled = False`. On an enrolled account that is a silent downgrade: one
request from the account owner turns the second factor off, and with
`REQUIRE_ADMIN_MFA` on it is a self-inflicted lockout. It now answers `409`
while a factor is live; re-enrolling goes through `disable` first, which costs a
code. The rule is the same one D-124 established for enable/disable, arriving at
a third operation: **every transition of the second factor costs the second
factor.**

**A second one, found by the test rather than by reading.** A wrong code
re-rendered as *"Not enabled"* while the pending secret was still stored. The
user was told nothing was in progress and offered to start over — the half-done
attempt looked like it had never happened. It now says *"Setup started, not
confirmed"* and explains that a new key replaces the old one.

**Tests** (`tests/test_admin_mfa_page.py`, 5), and two of them were wrong before
the code was:

- the disable test assumed the code that *enabled* the factor would also turn it
  off. It does not, and that is correct — D-124 spent it. The test now uses a
  fresh step of the window, and asserts the replay is refused.
- the "wrong code" test asserted over **every** row in `users`, so it failed on
  an earlier test's legitimately enrolled account. Scoped to its own admin. Same
  class of error as measuring the harness: an assertion has to be about the
  subject, not about whatever else is in the database.

Removing the `409` guard fails exactly one test. Full suite 517.

**Left to the deployment:** flipping `require_admin_mfa` to `True`. The code now
supports it; someone has to enrol the existing admins first. That ordering is the
whole reason this was a code gap and not a one-line change.

---

## D-143 — the suite cleared the wrong store when a local Redis was reachable (test infrastructure, fixed)

**Symptom.** A developer ran the suite on a Mac: **251 failed, 257 passed, 9
errors** — every failure a `429 rate_limited` on login/register/contact routes,
plus their cascades (`no email token found in the outbox`,
`KeyError: 'access_token'`, `303` where a `400`/`403` was expected). CI and the
sandbox stayed green at 517. Nothing in the report pointed at Redis; nothing in
the code obviously did either.

**Cause.** `ratelimit._resolve_backend()` prefers Redis whenever one answers
its ping, and the autouse `_reset_rate_limits` fixture called
`reset_backend_cache()` and cleared `._memory._hits` — the **wrong store** once
Redis was the backend. The counters lived in Redis, survived between tests and
between runs (the register bucket's window is an hour), and the shared
`testserver` IP budget burned after a handful of logins; everything downstream
429'd. A machine running `docker compose up` *always* has that Redis: compose
publishes `redis:8-alpine` on `localhost:6379`. So the suite was green in CI
(no Redis) and broken on exactly the machines that follow the documented local
setup.

**Reproduced, not assumed.** Stood up a minimal RESP server on 6379. The first
version failed *silently and invisibly*: redis-py 8 opens with `HELLO 3` and
parses the reply as a map, a flat array reads as `AttributeError`, the app
treats that as "redis unreachable" and falls back to memory — the harness hid
the very condition it existed to create. With a correct handshake, the second
run of a two-file subset failed **15/20**, with signatures identical to the
report (`assert 429 == 201`, `assert 303 == 400`, `assert 429 == 403`).

**Fix.** The fixture pins `_backend = "memory"` after each reset: tests never
probe a developer's real Redis, and never clear a store they are not counting
in. Guard: `test_the_suite_runs_on_the_pinned_memory_backend`; discrimination —
revert the pin and the guard fails exactly when Redis is reachable. Full suite
**518 passed with Redis up, and 518 with it down.**

**Lesson.** A reset hook must target the store the code will actually read.
`reset_backend_cache()` looked like a reset and was only half one — it
re-resolved the backend, and the next resolution found the same reachable
Redis. Extends TESTING_GUIDE principle 4: proving the detector sees is not
enough; prove it is looking at the right object.

---

## D-144 — with `REQUIRE_ADMIN_MFA` on, a correct password could not reach the enrolment page (fixed)

**Severity: high (functional deadlock in the control D-141 built).**

D-141 made the admin UI refuse an un-enrolled admin when the setting is on —
correctly: no session, no dashboard. But the refusal page's advice ("sign in
to the app, open Two-factor in the admin sidebar") was **impossible to follow**:
the admin sidebar *is* the session the refusal withholds, and the app login
issues JWTs, not the admin cookie. The enrolment page (`/admin/mfa`, D-142)
sits behind that same session. So with the setting on:

```
correct password -> refusal page -> /admin/mfa requires a session -> login again
                 -> refusal page ... (loop)
```

A fresh install could never enrol anyone. The control was a **deadlock, not a
control** — and the documented workaround (turn the setting off, enrol, turn it
on) is exactly the kind of out-of-band step that gets skipped in production.

**Fixed** with an **enrolment pass**: when the password and the admin-role check
pass but the account has not enrolled, the login issues a second credential
(`typ=admin_enrol`, 30 minutes, same revocable family machinery) and redirects
to `/admin/mfa`. Narrow by construction:

- `get_admin_user` decodes `admin_web` **only** — every other admin page
  refuses the pass without knowing it exists (default-deny, not a path
  allowlist);
- `get_enrol_user` (the enrolment routes only) accepts a full session *or* the
  pass;
- `resolve_enrol_session` **kills the pass the moment the account enrolls** —
  it exists for one condition and must not outlive it, or a 30-minute
  password-only credential would keep working on an account that has since
  proven the second factor;
- the API login still answers `403 mfa_required` (unchanged — D-141's other
  door stays shut; the web is where enrolment happens).

Audit: a distinct `admin_ui_enrol_login` action, so "who bootstrapped, when"
is one query, not a filter on `after`.

**Tests** (`tests/test_admin_mfa_gate.py`, 6): the login routes to `/admin/mfa`
and the pass opens it; the pass does **not** open `/admin/`, `/admin/users` or
`/admin/audit`; the pass dies after enrolment; the API still refuses; the
enrolled-admin challenge is unchanged; the setting's default is pinned.
Discrimination: putting the mfa routes back on `get_admin_user` fails exactly
the two bootstrap tests.

---

## D-145 — `require_admin_mfa` now defaults to True (secure by default)

The last open item of `SECURITY_REVIEW.md` §5 that was a code decision. The
default was `False` with a comment "flip to True once admins are enrolled" —
which never happens on its own, and every fresh deployment inherited the weak
posture silently.

Now: `require_admin_mfa: bool = True`, `.env.example` says `true`, and the
bootstrap that makes it safe is D-144 — a correct password lands the operator
on `/admin/mfa` instead of a locked door. Opting out is a deployment decision
(`REQUIRE_ADMIN_MFA=false`), not the default.

**The suite runs with it off** (`conftest` `setdefault`): the ordinary fixtures
are not all forced through MFA, and the tests that care turn the policy on
explicitly — the only way to tell "the policy holds" from "the suite happens to
allow it". The default itself is pinned at the pydantic field
(`Settings.model_fields["require_admin_mfa"].default is True`), because flipping
it back would otherwise be invisible everywhere except the next fresh
deployment — which is exactly where it would matter.

Discrimination: set the field default to `False` → `test_the_setting_defaults_to_on`
fails, and it is the only test that does.

---

## D-146 — the restore rehearsal now runs itself (scheduled CI)

`BACKUP_AND_RECOVERY.md` §7 listed "no automated restore verification in CI"
as the first missing thing: the rehearsal (D-086) was a script a human runs,
and "a restore script with no schedule never runs" is the doc's own line.

`.github/workflows/restore-rehearsal.yml`:

- **nightly** (03:17 UTC — off the hour, so a queued run cannot pile onto :00),
- **on demand** (`workflow_dispatch`),
- **on any change** to `scripts/**` or the workflow itself — an edit nobody
  exercised cannot sit behind a green badge.

It migrates a fresh `postgres:18` database, then runs the script **inside the
`postgres:18` image** (`docker run --network host`). That last detail is the
one that makes it work rather than look like it works: the runner's bundled
`pg_dump` is version 16 and **refuses** to dump from an 18 server — a "simple
cron" that had never actually passed would have been discovered at the worst
possible moment.

Still open and now stated precisely in the doc: this reheases dump → restore →
schema against a database *the workflow* created; wiring last night's
production dump in next is a schedule, not a gap in the script.

## D-147 — a lockout with an escalating cost, and an owner who hears about it (security control, Phase 35)

SECURITY_REVIEW §5's "lockout policy" item, built in the only shape the
no-third-party posture (D-093) allows:

**Backoff (`app/core/ratelimit.py`).** Every window that trips doubles the
account's next window — 60s → 120 → 240 → 480, clamped at 900s — remembered
for a day (sliding). Before this the cost of hammering an account was flat:
5 attempts every minute, forever — a throttle with no escalating cost. The
read half is a new `_MemoryStore.peek`, because `hit` would have bumped the
lock counter on every request: the window would then escalate because the
*victim* kept trying rather than because the attacker kept failing. The 429
carries the tripped key's window as `Retry-After`, so the client is told the
truth about when to come back.

**Notification (`app/modules/auth/lockout_notify.py`).** First trip of a
window → one email to the account owner through the outbox (D-063), at most
one per account per 4 hours. Three policies live inside it: only *existing,
active* accounts are emailed — a ghost account is throttled on purpose
(D-098: no account-existence oracle) but must never be emailed, or the
throttle becomes a relay that sends one message per window to any address an
attacker names; the lookup runs inside `identity_scope` (D-140's lesson —
outside it the tenant policies hide the row and the feature is silently dead
in production while every test stays green); and the hook is injected as
`on_account_lockout=...`, so `app.core.ratelimit` never imports the email
modules and a failing notifier costs an email, never the 429 (the raise
happens either way).

The D-127 exit covers the new keys: the memory path matches the `:acct:`
suffix, and `_redis_subject_keys` now yields the lock and notification-cooldown
shapes too — D-143's rule that a reset hook must target the stores the code
actually reads.

Not built: CAPTCHA — still blocked by D-093 (self-hosted only), stated as
such in §5. The MFA bucket is deliberately excluded (its subject is an MFA
token, not an account).

Guard growth, as its own docstring demands: the `identity_scope` allowlist
goes to 18 sites / 8 modules with `auth/lockout_notify.py`, reason recorded
in SECURITY_REVIEW's D-147 section. Discrimination: escalation disabled →
3 tests fail; wiring removed → the email test fails; route removed → the
page test fails (all probes restored from file copies).

## D-148 — the browser had no way to ask for a reset link (functional gap, found and fixed)

Found while writing D-147's email: the lockout notification tells the owner
to reset their password, and the reset *form* only completes a link that was
already emailed — asking for that link was API-only
(`POST /api/v1/auth/password/forgot`). A browser user, including one who had
just been locked out, had no page to start from, so D-127's exit was
reachable only through `curl`.

`GET/POST /forgot-password` (`app/modules/site/auth_pages.py` +
`templates/site/forgot_form.html`): request form →
`auth_service.forgot_password` → "check your email". It shares the
`auth_forgot` bucket with the API route (same name, same 3/300s limit), so
the page does not open a second lane of attempts against the same IP. The
response is byte-identical for known and unknown addresses — the test
compares `r.text` — and only the outbox row differs. Syntax is validated
with the API's own `ForgotPasswordIn`: a typo is a 400 the user can see,
existence is never revealed.

**Found, deliberately not fixed here — the site's `Sign in` / `Get started`
nav links (`/login`, `/register`) 404.** Those routes exist in the Flutter
app (`app/lib/app/router/app_router.dart`), which is where accounts live;
the server-rendered site has no session for a login page to establish and no
route that would read one, and the web build is not served by nginx yet. The
honest fix is a deployment/product decision (serve the app build, or design
a site session), not a page improvised in a security pass. Recorded so the
next reader does not rediscover it as a surprise.

Tests: `tests/test_site_account_pages.py` (4) — form renders; known and
unknown answer identically; bad syntax 400; page and API share one budget.

## D-149 — the rehearsal now restores the backup job's own artifact (reliability, Phase 36)

BACKUP_AND_RECOVERY §7's last precise note: the D-146 workflow proves dump →
restore → schema against a database *the workflow* created, which is not the
same as restoring **last night's production dump**. "That needs the backup
job's artifact wired in — a schedule, not a gap in the script." This is the
wiring.

`restore_rehearsal.sh` grows two modes alongside the original self-dump:

- `--from-dump FILE` — rehearse a specific artifact. Verifies the file first
  (`pg_restore --list` must succeed and the TOC must contain the
  `organizations` table data — a wrong or empty file fails before any
  database is touched), restores into a fresh scratch DB, and runs the same
  RLS/partial-index checks. Row counts are **skipped and said out loud**: the
  source has moved on since the dump was taken, so comparing them would
  either fail always or be edited away — the artifact's claim is that it
  restores and carries the schema controls, not that it is current.
- `--from-latest` — picks the newest `$BACKUP_DIR/mathtricks-*.dump` (the
  file `backup.sh` produced), so the on-host cron needs no shell gymnastics.
- **Freshness gate**: artifacts older than `REHEARSAL_MAX_AGE_HOURS`
  (default 26, `0` disables) fail. Rehearsing a stale dump proves last
  week's backup; a `backup.sh` cron that died must fail this rehearsal, not
  pass it. This is the difference between a green badge and a working alarm.

Schedules: `.github/workflows/restore-rehearsal.yml` now runs **all three**
modes (the new ones inside the same `postgres:18` container, artifact
written to the mounted workspace and removed after), and §3 documents
`/etc/cron.d/mathtricks-rehearsal` at 03:40 UTC — after the 02:15 backup
and after CI's 03:17 run, so a failure names one job.

**Found while testing, and the reason this was run and not just written:**
`set -o pipefail` + `pg_restore --list | grep -q` is a race — `grep -q`
exits at the first match, `pg_restore` then dies of SIGPIPE, and the healthy
dump fails intermittently (observed: one pass, one fail, one pass on
identical input). The TOC is now captured into a variable and matched with
a shell `case`; the same treatment went to `ls | head -n 1` in
`--from-latest`. Neither pipe survives review; both were caught by running
the modes repeatedly, not once.

Verification: 9/9 scenarios in the sandbox, run three times consecutively
(self, fresh artifact, corrupt, missing, stale + override, newest-picked,
empty dir, unset `BACKUP_DIR`); CI exercises all three modes on this PR.

## D-150 — the RTO is now a measurement, not an estimate (reliability, Phase 36)

BACKUP_AND_RECOVERY §7: "No measured RTO. The numbers in §5 come from the
size of the database today, not from a timed drill." Closed the only honest
way — by running the drill:

- **`scripts/rto_drill.sh [rows]`** clones the source database
  (`CREATE DATABASE ... TEMPLATE` — exact production schema, no alembic
  coupling, and a loud failure with instructions when a live connection
  blocks the clone, because a drill is a planned exercise), fills
  `audit_logs` — no foreign keys, append-only, and the table that actually
  grows — with near-random rows (compressible padding would flatter the
  numbers), runs the normal rehearsal against it, parses the result, and
  prints size, per-phase seconds, throughput, and a linear projection.
  Drops the drill database on success; leaves it behind on failure for
  inspection.
- **Every rehearsal now times itself** and ends with one machine-readable
  line: `TIMING mode=... dump_s=... restore_s=... verify_s=...
  total_s=... dump_bytes=...`. This is the part that outlives the drill:
  the number keeps arriving with real data — nightly in CI, nightly on the
  host — instead of being re-derived from table sizes. `stat -c %s` with a
  `stat -f %z` fallback, because the drill runs on Linux and on the Mac.
- **CI smokes the drill** (20 000 rows, inside the same `postgres:18`
  container): the point is that the script runs and its `TIMING` line
  parses, not that CI measures an RTO. An edit to a mode nobody exercises
  cannot hide behind the badge — the rule from D-146/D-149, applied here.

**Measured result (sandbox, 2026-12-17):** 1 000 000 rows → 986 MB table →
128 MB dump → dump 12 s, restore 11 s (11.6 MB/s of dump), verify <1 s,
total 23 s; projection 10 GB ≈ 15 min, 50 GB ≈ 74 min. The machine is
stated with the number — a drill that hides its hardware is half a
measurement. The production-host number is one command on that host
(`./scripts/rto_drill.sh`), recorded in §5 as the follow-through.

Discrimination: the drill *parses* the `TIMING` line and fails without it,
so deleting the timing instrumentation from `restore_rehearsal.sh` fails
the drill (and CI's smoke of it); a drill that cannot read its own output
must not exit green.

## D-151 — every page's Sign in / Get started link was a 404 (functional, found and fixed)

The site nav (`base.html`) has linked `/login` and `/register` since it was
written. Neither route existed: **"Sign in" and "Get started" 404'd on every
page of the site.** Found by following D-147's notification email down to
the recovery flow (D-148) and then looking at the nav.

The honest fix is not a server-rendered login page. Accounts live in the
Flutter app (`app/lib/app/router/app_router.dart` defines `/login` and
`/register`); the server-rendered site has no session for a login page to
establish and no route that would read one — a form here would authenticate
into nothing. So the routes now **redirect to the app**
(`frontend_base_url` + path), with two guards, because a redirect that hops
somewhere broken is worse than a 404 you can see:

1. **Same origin** (`frontend_base_url` pointing at this server): the hop
   would loop forever → honest page instead.
2. **Loopback target reached from a non-loopback host**: the production
   default (`localhost:5173`) left in place means the app is not configured
   on this deployment — sending a real visitor to *their own* machine is
   never right → honest page instead.

The dev case still works unchanged: browser on localhost, app on
localhost:5173 — both loopback, redirect stands. `DEPLOYMENT.md`'s
`FRONTEND_BASE_URL` row now carries the second consequence; the same
save/patch/restore settings fixture as the MFA gate tests keeps the
mutations out of the rest of the suite.

Discrimination (file-copy probes, all restored): routes removed → 3 tests
fail; loopback guard removed → the nav test fails (a Location appears where
none may); same-origin guard removed → the loop test fails. Tests live in
`tests/test_site_account_pages.py` (now 7: the D-148 four plus these
three).

## D-152 — a fresh deploy served 404s instead of a website (functional, found and fixed)

Found by sweeping every `href`/`action` in every template against the
mounted routes (the sweep that would have caught D-151 mechanically): on a
migrated-but-unseeded database **the entire public site 404s** — `/`,
`/features`, `/pricing`, `/about`, `/faq`, `/contact`, `/privacy`,
`/terms`. The markdown content exists (`backend/content/site/*.md`,
D-057), the routes and templates exist, but the only thing that ever ran
the seed was `/admin/cms/seed` — an admin button that requires a logged-in
platform admin, i.e. a person who already knows it exists. Nothing in
`DEPLOYMENT.md`'s first-boot flow mentions it, and `tests/test_site.py`
hides the gap by seeding in a module fixture, so the suite has always
passed on a site that a real deployment would not have.

**Fixed at the only place that runs on every deploy and cannot be
forgotten: app startup.** The lifespan now runs `seed_all` when — and only
when — the `pages` table is empty:

- *Empty-only* because `seed_all` updates in place: re-running it over an
  editor's work would silently revert the CMS to markdown. Zero rows is
  the one state where seeding cannot destroy anything.
- *One transaction* (the caller commits; `seed_all` itself never does): a
  crash rolls back whole and the next boot retries — no half-seeded site
  that the emptiness check then never repairs. A concurrent worker loses
  the unique-slug race loudly instead of interleaving.
- *Never fatal* (D-144's rule for boot paths): a seed failure logs a
  warning with the manual fallback (`/admin/cms/seed`) and the API still
  starts. Yesterday's behaviour was all-404s; a boot crash would be
  strictly worse.

**The permanent guard** is `tests/test_site_links.py`: it walks the
mounted routes (recursing `_IncludedRouter` — the same trap that made the
D-140 sweep see 4 paths out of 39, now fenced by a `>= 140` minimum so a
blind walker fails instead of passing vacuously), extracts every local
`href`/`action`/`src` from every template (fenced by a `>= 60` targets
minimum), asserts each resolves to a route pattern or a real file, and
live-GETs the concrete ones (fenced at `>= 30` checks,404/500 = fail).
D-151 is exactly "a template link with no route" — the day the nav was
written, this test would have failed.

Discrimination (isolated runs, restored from file copies): lifespan seed
disabled → `test_a_fresh_database_gets_the_public_site_on_first_boot`
fails; `/login` route removed → `test_every_template_link_resolves_...`
fails. Full suite 539 passed.


## D-153 — stale truth is a bug in the record (docs, closing sweep)

D-152 closed the last *code* gap of the current backlog, which left one class
of defect untouched: **claims**. A "still open" that has been closed for weeks
is exactly as wrong as a "fixed" that isn't — the record stops being the place
you can trust, and every future reader pays interest on it.

The sweep covered every `still open` / `not yet` / `TODO` / `FIXME` marker in
the repository's Markdown, each one checked against the decisions that came
after it. Six were stale:

- **SECURITY_REVIEW T8** still said MFA is "optional for privileged roles"
  (D-141..145 made `REQUIRE_ADMIN_MFA` default-on) and that setup/enable/
  disable confirmation codes accept a replay (D-124/125 routed every enrolment
  operation through `mfa.verify_or_raise`) — both rewritten as closed, with
  §5 pointed at what actually remains;
- **PROJECT_DECISIONS D-126** still listed exponential backoff and notifying
  the locked-out user as open — D-147 shipped both; annotated in place,
  keeping the two items that are still deliberate choices (unlock link,
  CAPTCHA) labelled as such;
- **PHASE_PROGRESS D-146 row** still awaited the production-dump rehearsal —
  D-149 did it; struck through with the closure;
- **PHASE_PROGRESS known issue** still called pg_trgm *and RLS* "not yet
  executable" — RLS shipped tables ago, pg_trgm with D-154; rewritten;
- **TESTING_GUIDE** claimed "text-search tests (Phase 6+) are
  marked/skipped accordingly" — no such tests ever existed; the sentence is
  replaced by what is true (migration 0017's availability behaviour);
- **DATABASE_SCHEMA** still said pg_trgm "enable in Phase 3" — a past-due
  instruction; both mentions now describe D-154.

Deliberately **not** touched, because they are current: §5's open list (CAPTCHA,
third-party auth — the standing D-093 decision), §7's two user-side blockers
(offsite rclone verification, one prod-host RTO drill), the Phase-17 "still
open for Phase 17" notes (chronology — the very next entries in the table
close each one), Dart versions "not yet pinned (by design)", and the SR:865
correction entry (it documents its own correction).

The promised citation check rode along: every backticked file path in the
Markdown resolved — 189 distinct paths, **0 dead** once the three non-file
meanings are accounted for (route paths like `/robots.txt`, npm-tarball
provenance like `dist/htmx.min.js`, and module-relative shorthands like
`auth/mfa.py`). Docs-only; no code changed.

## D-154 — the Phase-3 search index, delivered by availability (migration 0017)

`DATABASE_SCHEMA.md` has promised pg_trgm for admin question search "in
Phase 3" since it was written, and `PHASE_PROGRESS.md` carried it as "not yet
executable" — true, but for a reason nobody had written down: the embedded PG
bundle the test suite boots has no contrib modules, so an unconditional
`CREATE EXTENSION pg_trgm` kills every local run. The plan was blocked by the
test harness and recorded as blocked by the calendar.

Availability decides now, not the calendar. Migration `0017` reads
`pg_available_extensions` first:

- **present** (production's and CI's `postgres:18` image — contrib ships with
  it): create the extension and `ix_questions_statement_trgm`, a GIN trigram
  index over `questions.statement`, which is what the admin's
  `statement ILIKE '%…%'` search needs to stop seq-scanning. The query text
  does not change — only the plan does, so nothing about correctness moves;
- **absent** (embedded bundle): a clean no-op. Search keeps working,
  unindexed, and the suite keeps running.

The guard is `tests/test_trgm_search_index.py`: one equivalence — *index
present iff extension available* — plus the index shape (`USING gin`,
right column) when present. Discrimination is split across environments and
the split is stated in the test's docstring rather than hidden: locally, a
dummy index planted without the extension makes it raise `AssertionError`
(probe run), and deleting the availability check from the migration kills the
whole session with `FeatureNotSupported: extension "pg_trgm" is not available`
(probe run) — that is the skip-branch; CI's Docker PG 18 is the create-branch,
where removing the `CREATE INDEX` fails the same test. `pg_trgm` is a
*trusted* extension, so the database owner that already runs alembic may
create it without superuser.

Downgrade drops the index and leaves the extension alone: an extension with
none of our indexes is inert, and dropping it would fail for any other
consumer. Docs updated in the same commit — DATABASE_SCHEMA's two Phase-3
mentions, the Known-issues line, TESTING_GUIDE's stale "text-search tests"
sentence plus the new test row.

Suite 540 passed (539 + 1), `ruff check app tests` clean.


## D-155 — one URL cannot serve two roles (prod compose, found by a real boot)

The API would not start on the first honest run of `docker-compose.prod.yml`:
the RLS guard (D-087) saw a superuser connection and refused — correct
behaviour, the control working as designed. The obvious repair, pointing
`DATABASE_URL` at `mathtricks_app`, exposed the second half of the problem:
`migrate` shares the image anchor's `env_file: .env` and had no URL of its
own, so alembic would inherit the app's — and the app role is *deliberately*
denied DDL. The first new migration after a "fixed" `.env` would have failed
on `CREATE TABLE`, from a job whose whole purpose is to run it.

The design had already said what to do. `.env.example`:

    # Set DATABASE_URL above to use mathtricks_app, and POSTGRES_OWNER_PASSWORD
    # here for the `migrate` service (which needs DDL rights the app role must
    # not have).

— and the compose file never used that variable for the migrate service.
The intent existed; the wiring did not. A comment describing a configuration
that no file enforces is a wish, not a design.

**Fixed**: the `migrate` service now sets

    DATABASE_URL: postgresql+psycopg://mathtricks_owner:${POSTGRES_OWNER_PASSWORD}@postgres:5432/mathtricks

so one `.env` carries both roles: the app connects as `mathtricks_app`
(never superuser, never BYPASSRLS — the guard's precondition), the job
connects as the owner (DDL the app must not hold). Two details worth the
lines they cost:

- **YAML merge keys replace, they do not deep-merge.** A local
  `environment:` key on `migrate` would have discarded the anchor's
  `ENVIRONMENT`/`DEBUG`/`DOCS_ENABLED`, and the job would have run with
  `ENVIRONMENT=local`. The three overrides are repeated, with a comment
  saying why — the trap is invisible until something reads settings.
- **Legacy volumes.** `init-db.sql` fires only on an empty data directory, so
  a cluster initialized before the role split has no `mathtricks_owner` at
  all — DEPLOYMENT now says exactly what to run once by hand (create the
  role, transfer ownership, then the two documented SQL steps).

**Guard**: `tests/test_prod_compose_contract.py` — four text-level tests (CI
has no Docker, so the file *is* the interface): every `DATABASE_URL` literal
in the compose must sit inside the migrate block (api/worker/beat inherit
the app URL from `.env`, never pin their own); migrate must name
`mathtricks_owner` and `${POSTGRES_OWNER_PASSWORD}` and must not mention
`mathtricks_app`; the three anchor overrides must be repeated;
`.env.example` must keep documenting both variables. Discrimination: delete
the environment block → two tests fail; give `api` its own `DATABASE_URL` →
the placement test fails. Both probes run and restored.

Suite 544 passed (540 + 4), `ruff check .` clean.


## D-156 — beat's schedule file versus the read-only rootfs (found by a real boot)

Third finding from the first honest run of `docker-compose.prod.yml`, and the
same shape as D-155: a hardening decision and a runtime need that had never
been executed together. The beat container inherits `read_only: true` with
`tmpfs: [/tmp]` — deliberate, and right (the API must not be able to write to
its own filesystem). Celery beat, however, persists its schedule as
`celerybeat-schedule` in the current working directory by default. On a
read-only rootfs that is `OSError: [Errno 30] Read-only file system`, and the
container restart-loops forever.

Two fixes were available and only one is acceptable:

- **weaken the hardening** — drop `read_only` for beat, or mount a writable
  volume over the workdir. This buys one working scheduler by removing the
  property the whole service block exists to guarantee;
- **move the file** — `--schedule=/tmp/celerybeat-schedule`. `/tmp` is
  already the sanctioned writable path (tmpfs), celery has always taken the
  schedule location as a flag, and nothing about the schedule's durability
  matters: it is rebuilt state, not data. On restart the schedule is
  re-primed from the beat entry — losing it costs at most one tick's timing.

The second was taken. The guard keeps both halves honest:
`test_beat_schedule_lands_on_the_writable_tmpfs` asserts beat still has
`read_only: true` **and** carries `--schedule=/tmp/` — so a future edit can
regress into a crash loop (flag dropped) or into a loosened rootfs
(`read_only` dropped), and both fail the suite. Discrimination: flag removed
→ test fails (run and restored).

Found alongside, on the same boot, and fixed on the user's side rather than
in the repo: `.env` still carried the dev defaults
`redis://localhost:6379/...` — inside a container `localhost` is the
container, so readiness answered `redis: error` and beat/worker could not
reach the broker. The compose hostname (`redis://redis:6379/0`) is the
production value; DEPLOYMENT's env table now says so.

Suite 545 passed, `ruff check .` clean.


## D-157 — a healthcheck that can never pass (worker and beat)

The image declares `HEALTHCHECK ... curl -fsS http://localhost:8000/healthz`
— correct for the API container, and inherited unchanged by `worker` and
`beat`, which run celery and serve no HTTP at all. Both therefore sat at
`(unhealthy)` for their entire lives while working perfectly, and
DEPLOYMENT's `docker compose ps  # everything healthy` became a criterion
the stack could never satisfy.

The available fixes were: give celery an HTTP endpoint it does not need (a
tiny server per container, just to be curlable), invent a broker-roundtrip
healthcheck (`celery inspect ping` — a real check, but a multi-second app
import every 30s per container, failing whenever redis blips rather than
when the worker is actually dead), or **disable it**. Disabled: container
liveness for a celery process *is* the restart policy — if the process
dies, the container exits and restarts, and `ps` says `Restarting` rather
than a green checkmark over a broken service. A healthcheck that cannot
flip to unhealthy carries no information; reporting one that is always red
carries misinformation.

**Guard**: the contract suite requires both service blocks to contain
`healthcheck:` with `disable: true` — so neither inheritance (block
removed) nor a well-meaning re-enable (disable removed) passes silently.
Discrimination: disable removed → test fails (run and restored).

Suite 546 passed, `ruff check .` clean.


## D-158 — the deploy host now has its own RTO number (§7's last drill note closed)

D-150 measured the drill on the dev sandbox and said so, then left one
sentence standing: the production host still had to run it. It has. On the
machine that runs `docker-compose.prod.yml`, in-container (the compose
publishes no DB port on purpose, so the drill runs inside the postgres
container over the local socket with the API stopped — a TEMPLATE clone
refuses live connections, and that refusal is the drill being honest):

    TIMING mode=self dump_s=9 restore_s=10 verify_s=0 total_s=19 dump_bytes=133991710

1 M synthetic audit rows → 985 MB table → 128 MB dump; dump 9 s
(14.2 MB/s), restore **10 s** (12.8 MB/s), total rehearsal **19 s**;
linear projection on that host: 10 GB ≈ 13.4 min, 50 GB ≈ 66.8 min —
against the sandbox's 15 / 74 min, i.e. the same shape, a slightly faster
disk.

Both machines now carry their own number in §5, and §7's RTO bullet is
struck through. What remains in §7 is one line: the offsite copy, which
needs object-storage credentials this environment does not have.

No code changed; the script, the `TIMING` contract and the nightly
rehearsal are D-150's and needed no edits.


## D-160 — the web target crashed at startup: drift wants its wasm options

First honest `flutter run -d web-server` of the app (Phase 10's target list
has always included Web) died in `main()`:

    Error: Invalid argument(s): When compiling to the web, the `web`
    parameter needs to be set.
    package:drift_flutter/src/web.dart 12:5  driftDatabase
    package:mathtricks_app/main.dart 38:26  main$

`driftDatabase(name: 'mathtricks')` was written for the native path, where
the `web` argument is optional and ignored. On the web the conditional
export swaps in `src/web.dart`, which *requires* it — the app never got far
enough to make a single API call.

**Fixed** at the call site: pass `web: DriftWebOptions(sqlite3Wasm:
Uri.parse('sqlite3.wasm'), driftWorker: Uri.parse('drift_worker.js'))`.
The URIs are relative to `web/`, and both options are documented as "ignored
when drift is opened on native platforms", so one call compiles for every
target — verified against `drift_flutter`'s own source (`connect.dart`,
`web.dart`, `native.dart` all take the same signature) and the package's
doc example, which shows exactly this shape.

The assets are not in the repo: `web/` itself is a local `flutter create`
product (the platform folders were never committed), so the two files come
from the drift release matching `pubspec.lock` (2.35.4 → release tag
`drift-2.35.4`, assets `sqlite3.wasm` + `drift_worker.js`) and are dropped
next to `index.html` on the dev machine.

No backend change; the CI has no Flutter, so the running app on the dev
machine is the verification — without the fix it dies in `main()` with the
error above, with it the engine boots.


## D-161 — the UI pass: a real design system, light/dark, and celebrations

The app was functional but plain: a stock indigo seed, one AppBar theme,
bare button stacks, `ThemeMode.system` hardcoded with no way to change it,
and no celebration anywhere. This is the "fang-level" pass the product
owner asked for — built on the architecture the app already had, not
around it.

**Design system.** `AppTheme` now themes every component features
actually use — cards, inputs (filled + focused borders), the three button
kinds, dialogs, snackbars, chips, list tiles, dividers, FABs, bottom
sheets — plus a tuned type scale (weight and tracking only, so text
scaling keeps working). Light and dark come from one `_build(brightness)`
with `ColorScheme.fromSeed`, so the two schemes cannot drift apart.
Geometry still flows exclusively through the `AppTokens` ThemeExtension
(SYSTEM_ARCHITECTURE §4.2); `AppColors` gained `violet` (brand gradient
end) and `gold` (rewards accents), and `AppGradients.brand` is the one
gradient any feature may use.

**Theme mode (D-161a).** `ThemeCubit` (app layer) holds `system → light
→ dark`, persisted in `SharedPreferences` — chosen over hydrated_bloc's
storage because the app's primary target here is the web, where
`shared_preferences` is a plain localStorage shim and needs no storage
directory ceremony. `main()` is now async and loads the mode before the
first frame, so there is no flash of the wrong scheme. `ThemeModeButton`
cycles the three modes from the AppBar and collapses to nothing when no
`AppScope.theme` is present — minimal test harnesses build their pages
bare, and an AppBar action must not throw from a missing dependency.
(flutter_bloc 9's `BlocProvider` exposes only the throwing `of`, so the
cubit is read through the scope and handed to `BlocBuilder(bloc: ...)`,
exactly as `OrganizationSwitcherAction` does with auth — see D-163.)

**Celebrations and motion.** `CelebrationLayer` wraps a screen and
exposes `of(context).fire()`; it also supports `autofire`, which bursts
on every *rising edge* of the flag (mount, or false → true across a
rebuild) — one mechanism covers "first correct answer", "rewards loaded",
and "refresh landed". Confetti fires on a correct practice answer and on
every rewards load. Entrance motion uses `flutter_animate`, always
one-shot: widget tests call `pumpAndSettle`, and a looping animation on a
pumped screen would hang them forever. That constraint is also why
`shimmer` (infinite by nature) appears only on the browse screen's
loading skeleton — a surface no widget test pumps, since those tests
drive `ContentTreeCubit` directly.

**Libraries.** Added `shared_preferences`, `confetti`,
`flutter_animate`, `shimmer`. Deliberately *not* added: `google_fonts`
(downloads fonts at runtime — wrong for an offline-first app),
`lottie` (animation assets for no current need), and any charting or
hero package before there is a screen that needs one.

**What must not break.** Every string and widget type the 17 existing
test files assert is preserved — `MathTricks`, `Welcome back`,
`Offline-first math practice`, `Correct!`/`Not quite`, the reward
balances, `FilledButton`-with-`Sign in`, the single splash
`CircularProgressIndicator`, the rewards `ListView` drag. New widget
tests cover the theme cubit's persistence/cycle, both schemes' component
themes, and the celebration layer's fire/autofire paths. Verification is
the local toolchain — `flutter analyze` + `flutter test` + a run on the
dev machine (this environment has no Flutter SDK); structural balance of
all eighteen touched files was machine-checked before push.


## D-162 — json_serializable floor: ^6.15.2 demanded Dart 3.12, the pin ships 3.11

`flutter pub get` after the D-161 additions died with:

    The current Dart SDK version is 3.11.0.
    Because no versions of json_serializable match >6.15.2 <7.0.0 and
    json_serializable 6.15.2 requires SDK version ^3.12.0 ... forbidden.

Verified from the package's own repository: tags `json_serializable-
v6.15.0/1/2` all declare `sdk: ^3.12.0`; `v6.14.1` declares `^3.9.0` —
so 6.14.1 is the newest release the pinned toolchain (Flutter 3.50.x →
Dart 3.11, D-010) can ever select. A caret floor of ^6.15.2 made the
solver reject every candidate, which fails the *entire* solve even though
the package is only a dev dependency.

**Fixed**: floor lowered to `^6.14.1`. The solver picks 6.14.1 on Dart
3.11 and will pick 6.15.x by itself the day the toolchain ships Dart
≥ 3.12 — no second edit needed later. Codegen output is unchanged (the
generated files were produced by an earlier resolution and the
`@JsonSerializable` surface used here is identical across these
versions).


## D-163 — first `flutter analyze` after D-161: four corrections, all mine

The toolchain moved (D-010 pin line: `flutter upgrade` took the machine
from Flutter 3.50.0 / Dart 3.11.0 to **3.50.3 / Dart 3.14.3**, which is
what unblocked `pub get` — go_router 18 and json_serializable 6.15 both
want Dart ≥ 3.12), and the first honest `flutter analyze` + `flutter test`
then found exactly four issues, all in the D-161 additions:

1. **`BlocProvider.maybeOf` does not exist in flutter_bloc 9** — verified
   from the package source (`packages/flutter_bloc/lib/src/bloc_provider.dart`
   at `flutter_bloc-v9.1.3`: only `of`, which throws). The button now
   reads the cubit from `AppScope.theme` (optional field, so bare test
   harnesses survive) and passes it to `BlocBuilder(bloc: ...)` — the
   pattern `OrganizationSwitcherAction` already used. `main()` accordingly
   dropped the `BlocProvider` wrapper for an explicit `bloc: theme`.
2. **The categories import patch was a silent no-op** — it anchored on a
   `node_cubit` import that file never had, so `SkeletonList` resolved to
   nothing ("isn't a class" → "Not a constant expression"). Re-anchored on
   the real `content_tree_cubit` import. Lesson re-learned: string
   patches must assert, not assume.
3. **`ConfettiController` has `play()`, not `fire()`** — the layer's docs
   and call sites speak `fire()`, so a two-line extension
   `ConfettiFire on ConfettiController { void fire() => play(); }` makes
   the documented API real instead of renaming every call site.
4. **The new test imported `flutter/material.dart`** — deprecated since
   v3.47 (D-054); switched to `material_ui`.

With those four applied: `flutter analyze` clean and the suite (17
pre-existing files + 3 new) compiles and runs on3.50.3.


## D-164 — the mobile shell: bottom navigation, drawer, Activity, Profile

The app read like a website in a phone frame: every screen was its own
island, there was no persistent navigation, and the two things a user
expects after signing in — "my activity" and "my profile" — did not
exist. This is the premium-mobile pass.

**Shell.** `AppShell` wraps exactly the five top-level routes (`/`,
`/categories`, `/activity`, `/rewards`, `/profile`) with a Material 3
`NavigationBar` and a `NavigationDrawer`-style drawer behind a
hamburger; full-screen flows (practice, node detail, auth) stay outside
on purpose. Tab selection is derived from the path, so `/node/:id`
highlights Browse. Pages keep their own Scaffold — the shell's owns the
drawer and the bar — and the hamburger reaches the shell drawer through
a tiny inherited scope (`AppShell.maybeOpenDrawer`), which returns null
in bare harnesses and collapses the button instead of throwing.

**Drawer.** Identity header (brand mark, display name, email), the five
tabs with the current one selected, a theme cycle row, and Sign out
(`AuthCubit.logout` — the router guard does the rest).

**My Activity.** Reads `local_sessions` — the same rows the sync engine
drains — so it works offline by construction: totals (sessions,
questions, accuracy) over up to 50 recent runs with per-session
correct/total and date, plus an empty state that points at the practice
loop. `ActivityCubit` is injectable (D-046 pattern); with no scope the
page renders its empty state, never throws.

**Profile.** The proper user area: identity card (brand-mark avatar,
name, email, verified / MFA / organization chips), Appearance
(`SegmentedButton` driving `ThemeCubit` — system/light/dark),
Notifications (the D-166 daily-reminder switch), Account (two-factor
status), and Sign out. `auth` is injectable; sections degrade when the
scope is absent.

New widget tests cover the shell (nav across all five tabs, identity on
Profile, empty Activity) using the existing fake-repository pattern;
every pre-existing assertion (strings, `NavigationBar`-free counts they
make, the direct-mount rewards harness) is untouched.


## D-165 — first-run onboarding, wired into the router without breaking it

Three screens (`OnboardingPage`, `PageView`): welcome with the brand
mark, how-it-works (offline / sync / rewards), and the notification
opt-in — with Skip always available and a dot indicator plus
Next/Get started action.

The flag is a `SharedPreferences` bool (`onboarded`), and the router
reads it **synchronously** inside its redirect — no splash-state
machinery. `buildRouter` grew an optional `prefs` parameter:

- `prefs == null` (every existing widget test) → the onboarding branch
  never runs and redirects are byte-identical to before;
- `prefs != null` (production, and the two new tests) → signed-out users
  landing anywhere outside the auth forms and email-recovery links are
  parked on `/onboarding`; finishing (or Skip) flips the flag and goes to
  `/login`; an already-onboarded visitor at `/onboarding` is sent to
  `/login`.

The auth-recovery paths stay reachable while signed out so an emailed
link can never deadlock behind onboarding, and `authRedirect` itself —
the pure, unit-tested function — is untouched.


## D-166 — notifications: local daily reminder now, FCM next (needs a decision)

**Shipped:** `NotificationService` (core/notifications) over
`flutter_local_notifications` ^23 — init, an explicit permission flow
(Android `requestNotificationsPermission` + iOS `requestPermissions`,
verified against the package source at `master`, version 23.2.0), and
one daily "keep your streak alive" reminder via `periodicallyShow` with
`AndroidScheduleMode.inexactAllowWhileIdle` (no exact-alarm permission
to chase; a few minutes of drift on a reminder is harmless).

Guard rails, because this code must never be the thing that breaks:
- every entry point no-ops on `kIsWeb` (the plugin has no web
  implementation and the dev loop is web);
- every plugin call is wrapped — a device without notifications degrades
  to "toggle does nothing", it does not crash;
- the switch state lives in `SharedPreferences` (`daily_reminder`), so
  Profile reflects the choice across restarts;
- onboarding screen 3 is the first-run opt-in; Profile is the
  always-available control.

**Not shipped, deliberately:** real push (FCM). That needs a Firebase
project, `flutterfire configure` (google-services.json / GoogleService-
Info.plist are per-app files this repo does not have), and a backend
pipeline to send on events — adding the package blind would break the
Android build on the very next run. Same shape as the rclone blocker:
the day you create a Firebase project, the integration lands on top of
this service, which is the seam it plugs into.


## D-167 — UI/UX pro-max: skills-driven pass, CSP-safe confirmations, dashboard charts, storytelling landing

**Skills explored (all four, as asked):** `ajianaz/skills-collection`
(flutter-enterprise — validates the feature-based layout we already run),
`nextlevelbuilder/ui-ux-pro-max-skill` (the working one: priority checklist
+ local search over styles/palettes/charts — used for the dashboard chart
choices and the pre-delivery rules), `motiondivision/motion` (motion/audit
lens — applied as the review frame; its React code does not transfer to
Flutter), `zjunlp/Skills` (biomedical/scientific graph skills — not UI
applicable, recorded so the exploration is honest).

**Admin dashboard, fang-level:** 8 KPI cards + three charts over the real
data — 14-day signups vs XP (dual-axis line), audit-action mix (doughnut),
published content inventory (bar) — each with a "view as table" fallback
(charts must not communicate by colour alone). Chart.js 4.6.3 vendored from
npm (grepped: zero `eval(`/`new Function`, so it survives `script-src
'self'`), VENDOR.md row + `test_static_assets` EXPECTED entry together.

**The find that mattered:** `script-src 'self'` (D-085) blocks inline event
handlers, and every admin template used them — so every `confirm()`, the org
switcher's auto-submit, the reward quick-fill buttons and the level-form
show/hide were **silently dead** in a real browser (tests only parse HTML).
All of it now runs through `static/admin.js` delegated `data-*` handlers;
templates contain zero inline handlers. The CSP posture test's
`DATA_SCRIPT_TYPES` gained `application/json` (the dashboard data island —
non-executable, the same category as `ld+json`).

**Landing page = story, not a slide:** problem ("day four") → a day in three
beats → product proof → one CTA. No emoji icons (inline SVGs), cursor-pointer,
150-300 ms hover transitions, focus-visible rings; SEO head blocks and the
seeded `home.md` title/description untouched (tests pin them).

**Flutter home:** "How a day goes" story strip (the landing narrative where
the learner lands), two-column layout at ≥900 px (widget tests run at 800 px
and stay on the unchanged single column), and the account button now points
signed-in learners at /profile instead of /login — an auth-login screen
should not appear in a signed-in session. Sign-out (profile + drawer) opens
a confirmation popup, same shape as the practice page's "Leave practice?".

**Open question for the user:** what "auth.login showing in the admin panel"
looked like on their machine — admin login is a separate cookie/flow with a
valid-session redirect (verified), so the Account→/login leak above may have
been it, or there is a surface still to find.


## D-168 — quiz-hub stage 1: visual questions, one-click CSV template, grouped admin, user progress

First slice of the aspirant-quiz-hub push (the full roadmap lives in
PHASE_PROGRESS under D-168). Everything here is backend/admin/app plumbing
the bigger stages stand on.

**Visual questions end-to-end.** `questions.image_url` (migration `0018`,
nullable, https-only): admin form field with live thumbnail, CSV/XLSX import
column with scheme validation in `validate_import_row`, `create_question` /
`update_question` plumbing, API payload key, and the Flutter practice screen
renders it (`Image.network`, errorBuilder → no image when offline or broken —
offline-first still holds). `javascript:` URLs are rejected at both the form
and import layers; tests pin both the roundtrip and the rejection.

**CSV import friction, cut.** The import engine already existed (all-or-nothing
validation, row-by-row report, .csv/.xlsx) but nobody could guess the column
contract: `GET /admin/questions/import/template` now serves a ready-made
`questions-template.csv` (headers + three example rows, one with an image URL),
linked from the import page.

**Admin scan-ability.** The sidebar ships as a flat 13–16 item list — and seven
modules each carry their own NAV copy with slightly different members. The
template now groups by id (Overview / People / Quiz & content / Website /
System) with a "More" fallback so an unknown id can never silently disappear;
the dashboard gained a quick-action row (New question · Import · New category ·
Levels · Users).

**User management shows engagement.** `/admin/users/{id}` gained a Progress
card — total XP, current/longest daily streak, last activity date — next to
profile, roles and the audit feed, so retention questions are answerable from
one screen.

Verified: `ruff check` ✓ · full pytest exit=0 ✓ (5 new tests: image roundtrip,
scheme rejection ×2 at form/import, template contract). Flutter
`analyze`/`test` → user rerun.


## D-170 — AdMob integration (demo units) + privacy disclosure

`google_mobile_ads ^6.0.0` behind a facade (`core/ads/ad_service.dart`)
that is a no-op everywhere it cannot work: web (no plugin implementation),
desktop, widget tests (host VM), and any init failure — callers only see
`supported` and futures that complete, never an exception. The home page
gains one banner slot (Google's **demo unit** as the default, swappable via
`--dart-define=AD_BANNER_ID=`); `preloadRewarded`/`showRewarded` ship with
the service so the level-unlock flow (D-169) has its reward primitive
ready. The privacy policy gained the AdMob disclosure section (ad id,
opt-out links, Plus = no ads) — AdMob approval requires exactly this.

Android build note: the plugin needs core-library desugaring; `android/`
is local to the user's Mac, so the exact gradle blocks were sent in the
reply rather than committed here.

## D-171 — Razorpay learner payments (Plus ₹99/month)

Revenue path for the aspirant hub. **The site has no session** (D-151 —
its Sign in link hands off to the app), so checkout lives in the app and
the server exposes a bearer-authenticated API under `/api/v1/payments/*`:

- `POST /order` — validates against `PLANS` (Plus = 9900 paise / 30 days,
  matching the pricing card exactly), creates the Razorpay order through
  `payments/gateway.py` (httpx, basic auth), parks a `created` entitlement;
- `POST /verify` — HMAC-SHA256(order|payment, key_secret), then the row
  walks to `paid` with `expires_at`; idempotent on double-tap;
- `POST /webhook` — signature over the **raw body** with the webhook
  secret, `payment.captured` handled idempotently (Razorpay retries);
- `GET /entitlement` — the premium flag the app's ad-gate will read.

`user_entitlements` (migration **0019**): one row per attempt, unique
partial index on the order id because verify and webhook both resolve by
it. Settings default empty = **payments disabled** (503, no network) —
that is how local/CI run. Rate limits: 10 orders/min, 30 verifies/min.
Admin user page shows the active Plus expiry. Six new tests cover auth,
flow, bad signature, webhook idempotency and the disabled path; the
gateway itself is monkeypatched (no network in tests) while the HMAC
paths run for real — they are the trust boundary.

App-side checkout sheet (razorpay_flutter) = D-171b, next.


## D-172 — FCM push plumbing (token registration; sending awaits the service-account key)

With `google-services.json` delivered by the user, the app side is
unblocked: `firebase_core` + `firebase_messaging` init once from `main()`
(permission → channel → token → listeners), a background-isolate handler
is registered before the first frame, and the home mount POSTs the token
to `/api/v1/push/register` (upsert by globally-unique token, 30/hour
limiter, deduped in the client so repeat mounts are free). `device_tokens`
= migration **0020** — plain `uuid4` from the ORM, deliberately **no
pgcrypto extension** (the app role cannot create extensions; D-155).

Sending (`payments`-style) is intentionally NOT built yet: FCM HTTP v1
requires a **service-account key** the user has not provided — the sender
lands with that key, disabled-by-default like Razorpay. Foreground
messages render through the existing local-notifications stack; taps
deep-route in a later polish pass. The whole stack no-ops on web, in
widget tests, and whenever Firebase cannot start (bad/missing json).


## D-171b — in-app Plus checkout (Razorpay sheet)

Completes the revenue loop inside the app (the site has no session —
D-151). `razorpay_flutter ^1.3.0` (resolves 1.4.x) behind
`CheckoutService`: create order on the server → native sheet → HMAC
verify → entitlement cached. **No key material in the app** — `key_id`
and amount arrive from `/payments/order`; failure paths all resolve to
user-facing dialogs, never throws, no-ops on web/tests. Profile gains a
**Plus card** (₹99 upgrade for free learners, expiry for Plus ones),
and the home banner now checks entitlement first — **Plus = no ads**,
which is what the privacy policy promises. Deliberate v1 scope: Android
+iOS only (same as FCM); token-vs-FID note from D-172 applies to the
sender, not to this flow.

## D-171c — outstanding before go-live (checklist)

- [ ] user: gradle google-services plugin (settings/app .kts blocks — sent in reply)
- [ ] user: Firebase service-account key → FCM sender (D-172b)
- [ ] user: minSdk ≥ 24 (firebase_messaging 17 requirement — check android/app/build.gradle.kts)
- [ ] user: real-device run — checkout sheet in Razorpay test mode + push permission
- [ ] me: FID migration (coordinated app+server) once firebase-admin sender lands


## D-169 — Levels: ad-unlocks, session play, countdown audio

The gamification loop is now end-to-end on the app side.

**Server** — unlock state stays *derived* (rules + progress); the one
stored exception is a rewarded-ad unlock: `user_level_ad_unlocks`
(migration **0021**, unique per user+level) read into `_is_unlocked` as
an override. `POST /progress/levels/{id}/ad-unlock` is idempotent,
rate-limited (30/h) and audited. `GET /progress/sessions/{id}/questions`
serves the session's exact selection in a stable order (same scope +
slice the session was created with) so resumes show the same set — this
endpoint was missing entirely; without it a client could not play a
server session at all. Level payloads gained `xp_reward`/`coin_reward`
for the cards.

**App** — new **Levels** screen (home card + drawer): locked cards offer
**Watch ad to unlock** (rewarded → server call → refresh), open cards
start a run. `LevelSessionPage` drives the server session: start /
resume-from-409 (skips answered questions) / locked / error states,
instant local verdict via the shared `checkAnswer` engine (server stays
the authority — it re-scores every answer), feedback with explanation,
then a results view (score, XP, coins, new badges, newly-unlocked).
Leaving mid-run asks for confirmation and abandons the session so the
next start is clean.

**Countdown audio** (mega-scope item 4) — `CountdownTimerBar`, zero
dependencies: thin bar + tabular mm:ss, system click on each of the
last five seconds, expiry auto-submits (an empty answer scores 0). It
runs in both the existing free-practice form and level runs, whenever a
question carries `time_limit_seconds`.


## D-172b — FCM sender (disabled until the service-account key)

`notifications/fcm.py` mirrors the Razorpay gateway posture: empty
settings raise **503 `push_disabled`** before any network call. With
`FCM_PROJECT_ID` + `FCM_SERVICE_ACCOUNT_B64` (one base64 .env line) it
signs a RS256 JWT (PyJWT — already a dependency), fetches and caches an
OAuth token, and posts to the v1 `messages:send` API. Tokens FCM
answers NOT_FOUND are pruned from `device_tokens` on the spot, so the
table self-cleans. `POST /api/v1/push/test` (auth, 10/h) fires a test
notification at the caller's own devices — the end-to-end check for the
moment the key lands. Tests cover both postures with the sender itself
monkeypatched (zero network in CI), same as payments.


## D-173 — global branding: admin-editable name + logo (launch name RankAstra)

**Why now** (mega-scope item 9, rebranded from the pending name pick): the
brand has to be changeable without a deploy — name *and* logo — from the
admin panel, so the identity decision never blocks a ship. The launch name
is **RankAstra**, picked because it checked out unique best-effort (zero
hits on the open web; 404 on both npm and PyPI registries) while reading
like a real exam-prep brand (rank = the goal, astra = the weapon).

**Storage** — no migration: the pair lives in the existing
`system_settings` table under key `branding` as
`{"name", "logo_url"}`. `GET /api/v1/site/branding` serves it publicly
(defaults to RankAstra until first save); reads go through
`site/branding.get_branding()` (10 s cache, cleared on every write).

**Admin** — Settings → **Brand & logo**: name field + logo upload
(PNG/JPG/WEBP, ≤ 2 MB, magic-byte checked) saved under
`/static/branding/`, old file unlinked, audited as
`branding_updated`. Every Jinja environment (11 template hosts) gets
`branding()` + a live `site_name` proxy, so the site nav, admin sidebar,
login/invite/reset pages, titles/OG meta and JSON-LD follow the panel
immediately. Emails (verify/reset/lockout/invite), the TOTP issuer, the
Razorpay sheet name and the push-test title read the same source.

**App** — `core/branding/brand.dart`: `Brand` (ValueNotifier, default
RankAstra) bootstrapped cache-first from shared_preferences then the
public endpoint, exposed above the router via `BrandScope`
(InheritedNotifier) — splash/home/onboarding/plus strings update live.
`BrandLogo` (shared/widgets) swaps in the uploaded logo on all seven
BrandMark surfaces and falls back to the vector mark on missing/loading/
failed images. Markdown site content (about/features/privacy/terms/blog)
was rewritten to the new name at the source; already-seeded pages are
editable in Admin → Pages.


## D-174 — aspirant quiz hub on Home (mega-scope item 5)

The pivot ships **without a migration**: published content roots ARE the
subject cards. Admin adds a subject exactly like today (category root →
CSV import / admin tree), and it appears on the hub — so multi-subject
growth stays a content operation, not a schema change.

**Server** — `GET /api/v1/math/tree` roots now carry `question_count`:
one aggregate pass (published questions, soft-delete and tenant filters
identical to the content API itself) summed over each root's subtree.
Test pins published-only counting with a draft left out.

**App** — Home's first card slot becomes `_QuizHubSection`: a 2-up grid
of gradient subject cards (deterministic palette per title, monogram
chip, arrow affordance, `N questions` caption) that navigate straight
into the existing node drill-down (`/node/:id`). Section + staggered
cards use the D-161 one-shot entrance rule, so `pumpAndSettle` settles.
Loading is deliberately silent: the original Browse card renders until
the tree arrives and whenever the tree is empty, unreachable, or the
host has no AppScope — which keeps every pinned test string and the
signed-out flows green. Fetch follows the D-169 pattern (guard in
`didChangeDependencies`, `Future.microtask`).


## D-175 — notification tap routing (D-172 polish)

A tap used to only bring the app forward (`_onOpened()` was empty by
design). Now every delivered notification can carry `data.route`:

- **Client** — `safePushRoute()` whitelists internal paths (exact tabs
  plus `/node/`, `/levels/`, `/practice/` prefixes); external URLs,
  `//host` tricks and unknown screens are dropped. `PushService.init`
  takes the `GoRouter` from `main()`, FCM open/initial messages route
  through `_goRoute` (never throws from a callback), foreground
  notifications hand their route to the local-notification payload so
  the local tap routes too, and `flutter_local_notifications` is now
  initialised with a response handler. No route / no router = the v1
  behaviour (app comes forward).
- **Server** — the test push sends `route: "/"`, and `test_push` pins
  the contract.
- **Contract for future senders**: pass `data={"route": "/node/<id>"}`
  (or any whitelisted path) to `send_to_user` / `send_to_token`.
