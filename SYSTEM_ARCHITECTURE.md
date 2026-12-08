# SYSTEM ARCHITECTURE

**Document status:** Phase 1 — System Architecture and Technical Planning
**Last updated:** 2026-12-08
**Companion docs:** `OFFLINE_SYNC_DESIGN.md`, `PROJECT_DECISIONS.md`, `DATABASE_SCHEMA.md` (Phase 2)

---

## 1. Architecture Overview

One connected ecosystem, one backend, one central database, clearly
separated modules. **Modular monolith** — no premature microservices.

```
                        ┌──────────────────────────────┐
                        │           NGINX              │
                        │   TLS termination / routing  │
                        └──────┬───────────┬───────────┘
                               │           │
              /api/*           │           │  /admin/*, /, /blog...
                               ▼           ▼
                ┌──────────────────────────────────────┐
                │        FastAPI (single app)          │
                │  ┌──────────┐ ┌────────────────────┐ │
                │  │ api/v1   │ │ admin + website    │ │
                │  │ routers  │ │ Jinja2 + HTMX views│ │
                │  └────┬─────┘ └─────────┬──────────┘ │
                │       └──── services ───┘            │
                │  (business logic, never in handlers) │
                │       └──── repositories ──┘         │
                └───────┬──────────────┬───────────────┘
                        │              │
            ┌───────────▼──┐   ┌───────▼────────┐   ┌─────────────────┐
            │ PostgreSQL   │   │ Redis          │   │ Celery worker   │
            │ (source of   │   │ cache, rate    │   │ (email, sync    │
            │  truth)      │   │ limit, queues, │   │  jobs, content  │
            │              │   │ temp data      │   │  packaging,     │
            │              │   │ NEVER durable  │   │  notifications) │
            └──────────────┘   └────────────────┘   └────────┬────────┘
                                                             │
                        ┌────────────────────────────────────▼──────────┐
                        │ S3-compatible storage (Cloudflare R2 / MinIO)│
                        │ media, PDFs, content download packages       │
                        └─────────────────────────────────────────────┘

   Clients (all against the same API):
   ┌─────────────────┐  ┌─────────────────┐  ┌──────────────────────┐
   │ Flutter Android │  │ Flutter iOS     │  │ Flutter Web          │
   │ (offline-first) │  │ (offline-first) │  │ (offline-first lite) │
   └─────────────────┘  └─────────────────┘  └──────────────────────┘
```

**Rule:** No duplicate backends. Admin SaaS and public website are served
by the same FastAPI process (separate route modules and templates), not by
separate services.

## 2. Pinned Technology Decisions (Verified 2026-12-08)

All versions verified against PyPI / npm / GitHub on 2026-12-08. No guessed
version numbers. Exact patch pins are written into lockfiles at Phase 3.

### 2.1 Backend

| Component | Choice | Verified version | Source |
|---|---|---|---|
| Python | 3.14.x (slim Docker image) | 3.14 series | All key deps declare `Python :: 3.14` classifiers |
| FastAPI | `fastapi` | **0.165.2** | PyPI (requires-python ≥3.11) |
| ASGI server | `uvicorn` | **0.56.0** | PyPI |
| Validation | `pydantic` (v2) | **2.14.4** | PyPI |
| ORM | `sqlalchemy` (2.x) | **2.1.10** | PyPI |
| Migrations | `alembic` | **1.20.1** | PyPI |
| PostgreSQL driver | `psycopg[binary]` 3.x | **3.3.9** | PyPI |
| Redis client | `redis` | **8.2.0** | PyPI |
| Background jobs | **`celery`** | **5.7.0** | PyPI |
| Password hashing | `argon2-cffi` (Argon2id) | **25.1.0** | PyPI |
| JWT | `pyjwt` | **2.15.1** | PyPI |
| HTTP client (tests/integrations) | `httpx` | **0.29.0** | PyPI |
| Templates | `jinja2` | **3.1.6** | PyPI |
| Linting | `ruff` | **0.17.6** | PyPI |
| Tests | `pytest` | **9.2.0** | PyPI |

### 2.2 Infrastructure

| Component | Choice | Verified | Notes |
|---|---|---|---|
| Database | **PostgreSQL 18** (Docker `postgres:18`) | PG 18.7 current minor | PG 19 released 2026-11-19 — only 19 days old, too fresh for production start. Upgrade path to 19 is a standard `pg_upgrade` later. |
| Cache/queue/temp | **Redis 8** | redis-py 8.2.0 | Never a durable store (project rule) |
| Jobs | **Celery 5.7.0 + Redis broker** | PyPI | **arq rejected**: officially "maintenance only mode" (PyPI notice) — unsuitable for a many-year platform. Celery is heavier but active and battle-tested. |
| Proxy | Nginx | — | TLS, routing, rate limiting edge |
| Containers | Docker + Docker Compose | — | Single VPS deployment (D-008) |
| Storage | S3-compatible (Cloudflare R2 preferred; MinIO for local dev) | — | Media, PDFs, download packages |
| CI/CD | GitHub Actions | — | Tests, lint, build, deploy |
| Errors | Sentry (self-hosted or cloud) | — | Phase 19 |
| Backups | pg_dump cron + offsite copy | — | Phase 19 detail |

### 2.3 Admin + Public Website (server-rendered)

| Component | Version (npm, verified 2026-12-08) |
|---|---|
| HTMX | **2.0.11** (`htmx.org`) |
| Tailwind CSS | **4.3.5** |
| Alpine.js | **3.17.6** |
| Chart.js | **4.6.3** |

No Next.js, no TypeScript (project rule — change requires explicit approval).

### 2.4 Flutter Application

| Component | Choice | Verification |
|---|---|---|
| Flutter | **3.50.2 (stable)** | Latest stable tags in `flutter/flutter` (verified 2026-12-08) |
| Dart | Version bundled with Flutter 3.50.2 | Pinned automatically by the Flutter SDK |
| State management | BLoC/Cubit (`bloc`, `hydrated_bloc`) | Active — releases 2026-12-07 |
| Navigation | `go_router` | Pinned at Phase 10 via pub resolution |
| HTTP | `dio` | Pinned at Phase 10 via pub resolution |
| Offline DB | **Drift 2.35.4** (SQLite) | Active — release 2026-11-08 |
| Secure storage | `flutter_secure_storage` | Pinned at Phase 10 |
| Codegen | `freezed`, `json_serializable` | Pinned at Phase 10 |
| Animations | Lottie / Rive (choose one at Phase 11), confetti, audioplayers | Pinned when used |

**Dart package pinning policy:** `pub.dev` is not reachable from this
planning environment; therefore Dart packages are pinned during Phase 10 by
running `flutter pub get` against Flutter 3.50.2 and committing the exact
resolved versions in `pubspec.lock`. Compatibility verification = pub
resolution against the pinned SDK. No version numbers will be invented.

**Why Drift for offline storage:** works on Android/iOS **and** web
(IndexedDB/WASM), has first-class migrations, typed queries, and is actively
maintained (v2.35.4, Nov 2026). `sqflite` does not support Flutter Web, so
it is rejected for a three-platform codebase.

## 3. Backend Architecture (FastAPI)

### 3.1 Layering

```
Route handler (thin — validation + auth deps only)
        │
        ▼
Service layer (business logic, transactions, authorization rules)
        │
        ▼
Repository layer (SQLAlchemy queries only)
        │
        ▼
PostgreSQL
```

- Route handlers never contain business logic (API standards rule).
- Services receive repositories and external clients (Redis, storage) via
  dependency injection.
- Cross-cutting concerns as FastAPI dependencies: auth, permissions, tenant
  scoping, rate limits, idempotency-key handling, request logging.

### 3.2 Module layout (modular monolith)

```
backend/
├── app/
│   ├── main.py                # app factory, router mounting, middleware
│   ├── core/                  # config, security, logging, errors, rate limit
│   ├── db/                    # base model, session, redis client
│   ├── modules/               # one package per domain:
│   │   ├── auth/              #   routers/ services/ repositories/ schemas/
│   │   ├── users/
│   │   ├── math_content/      # categories, topics, questions, versions
│   │   ├── levels/
│   │   ├── gamification/      # xp, coins, badges, streaks, ledger
│   │   ├── practice/          # attempts, sessions, validation
│   │   ├── sync/              # offline sync endpoints, idempotency
│   │   ├── rewards/
│   │   ├── subscriptions/
│   │   ├── products/
│   │   ├── ads/
│   │   ├── organizations/     # tenant management (Phase 17 features)
│   │   ├── notifications/
│   │   ├── analytics/
│   │   ├── cms/               # website pages, blog, SEO
│   │   └── admin_api/         # admin-only JSON endpoints for HTMX views
│   ├── admin/                 # Jinja2 views (server-rendered admin SaaS)
│   ├── website/               # Jinja2 views (public site)
│   ├── workers/               # Celery app + tasks
│   └── templates/             # Jinja2 templates (admin/, website/)
├── alembic/
├── tests/
├── requirements/              # pinned lockfiles
└── pyproject.toml
```

Each module owns its schemas, services and repositories. Cross-module calls
go through service interfaces — modules never reach into each other's
tables directly. This keeps the monolith testable and later extractable if
scale ever justifies it.

### 3.3 API standards

- Versioned routes: `/api/v1/...` (route groups listed in the master spec).
- Pydantic request/response schemas for every endpoint.
- Consistent error envelope: `{ "error": { "code", "message", "details?" } }`.
- Cursor/offset pagination, filtering, sorting parameters standardized.
- `Idempotency-Key` header required on critical POSTs (attempts, rewards,
  purchases, sync events).
- Rate limiting via Redis (per IP + per user token).
- OpenAPI docs served in non-production; disabled or auth-walled in prod.

## 4. Flutter Architecture

### 4.1 Structure — feature-first Clean Architecture

```
app/
├── lib/
│   ├── main.dart
│   ├── app/                  # router, theme, DI, app-level blocs
│   │   ├── router/
│   │   ├── theme/            # Material 3 design tokens
│   │   └── di/
│   ├── core/                 # shared utils: network, errors, constants
│   │   ├── network/          # Dio client, interceptors, token refresh
│   │   ├── database/         # Drift setup, migrations
│   │   ├── sync/             # sync engine, queue, connectivity
│   │   └── storage/          # secure storage wrappers
│   ├── features/             # one folder per feature:
│   │   ├── auth/
│   │   ├── home/
│   │   ├── categories/
│   │   ├── practice/         # sessions, question UI, timed sprint
│   │   ├── levels/
│   │   ├── rewards/          # xp, coins, badges, streaks
│   │   ├── leaderboards/
│   │   ├── profile/
│   │   └── downloads/        # content download management
│   └── shared/               # widgets, l10n strings, design system
├── test/
└── pubspec.yaml
```

Each feature follows: `data/` (DTOs, Drift DAOs, API datasources),
`domain/` (entities, repositories-abstract, usecases), `presentation/`
(blocs, pages, widgets).

### 4.2 Design system (Material 3)

- Central tokens: colors (light/dark), typography, spacing, radius,
  shadows — consumed only via `ThemeExtension`s.
- Reusable components: buttons, cards, inputs, dialogs, skeletons, empty /
  error / offline states.
- Responsive: breakpoints for mobile / tablet / desktop; navigation rail on
  wide screens.
- Accessibility: dynamic text scaling, ≥44dp touch targets, keyboard
  navigation on web, reduced-motion support.

## 5. Admin SaaS + Public Website Architecture

- Same FastAPI app, separate route modules (`/admin/*`, public paths).
- Server-rendered Jinja2 templates + HTMX for interactivity (no SPA).
- Tailwind CSS 4 for styling; Alpine.js for small client behaviors;
  Chart.js for dashboards.
- Admin auth: separate session cookie (HttpOnly, Secure, SameSite=Lax),
  TOTP MFA for privileged roles, RBAC dependency on every view.
- Public website: SEO-first — crawlable HTML, canonical URLs, OG tags,
  structured data, sitemap/robots (Phase 15).
- CMS content served from the database; templates render sections from
  CMS-managed blocks (bounded dynamic content — not every UI element is
  remote-editable).

## 6. Database Strategy

- **PostgreSQL 18 = single source of truth.** Redis is never durable.
- Full ER design happens in **Phase 2** (`DATABASE_SCHEMA.md`).
- Conventions decided now:
  - UUID primary keys (`uuidv7()`-friendly ordering on PG 18).
  - Every tenant-owned table carries `organization_id` (nullable for
    platform-owned rows) — tenant scoping from day one (D-004).
  - Append-only ledger tables for XP/coins/rewards (no UPDATE on amounts;
    corrections = new compensating rows).
  - `created_at`/`updated_at` on all mutable tables.
  - Content versioning: `content_version` integer + `status`
    (draft/published/archived) on content entities.
  - Soft-delete (`deleted_at`) only where business history requires it;
    otherwise hard constraints.
- Alembic owns ALL schema changes — no manual DDL in any environment.
- PostgreSQL Row-Level Security as defense-in-depth for tenant tables
  (application-level scoping remains primary; RLS is the safety net).

## 7. Authentication Design

- **Argon2id** password hashing (argon2-cffi). No plaintext, ever.
- JWT access token (short-lived, ~15 min) + opaque refresh token
  (rotating, revocable, stored hashed server-side).
- Refresh rotation with reuse detection: a replayed refresh token revokes
  the whole token family.
- Google / Apple Sign-In verified server-side (ID token signature +
  audience checks). Apple required only on iOS build (Phase 10 decision).
- Email verification + password reset via Celery-sent emails.
- Logout-all = refresh-token family revocation per session/device.
- Admin sessions: separate cookie-based auth + **TOTP MFA** (privileged
  roles mandatory), reauthentication for sensitive operations.
- Rate limiting on auth endpoints (Redis), lockout with backoff.

## 8. Security Design (architecture level)

| Area | Control |
|---|---|
| Transport | TLS 1.2+ via Nginx; HSTS |
| Injection | SQLAlchemy bound params only; Pydantic input validation |
| XSS | CSP headers; Jinja2 autoescape; no innerHTML in HTMX flows |
| CSRF | SameSite cookies + CSRF token for admin form posts |
| CORS | Explicit origin allowlist for API (app/web domains only) |
| Uploads | MIME/extension/size validation; re-scan; stored outside webroot in object storage |
| Downloads | Authorized, expiring URLs (signed) — no public buckets |
| Secrets | Admin Secrets Vault: AES-256-GCM, master key from env/KMS, never beside ciphertext; write-only fields |
| Passwords | Argon2id; breach-list check at registration (optional) |
| Payments | Server-side verification + webhook signatures + idempotency |
| Audit | Append-only audit_log for sensitive operations |
| Errors | Generic messages externally; stack traces only in logs/Sentry |
| MFA | TOTP for admin roles |
| Principle | Least-privilege RBAC; permission checks in service layer |
| Pre-prod | Threat model + security review before production (Phase 18/19) |

## 9. Multi-Tenant Design (schema-level, features later)

- `organizations` table + `organization_id` on tenant-owned rows.
- Roles hierarchy: Platform Super Admin → Platform Admin → Organization
  Owner → Org Admin → Teacher → Manager → Student. Role definitions
  configurable in DB (not hardcoded enums where avoidable).
- Every service that reads tenant data applies tenant scope through a
  single mechanism (repository-level scoping helper) — no ad-hoc filters.
- Platform content vs tenant content: `organization_id IS NULL` = platform-
  owned (visible to all as baseline); tenant rows override/extend.
- Public student platform = platform-managed tenant row (uniformity).
- Cross-tenant access tests are a Phase 18 gate.

## 10. Deployment Architecture (D-008)

```
Internet ──► Cloudflare (DNS + optional CDN/proxy)
                 │
                 ▼
            VPS (single server, Docker Compose)
            ├── nginx        (TLS, routing, static)
            ├── api          (FastAPI + Uvicorn workers)
            ├── worker       (Celery worker)
            ├── beat         (Celery beat: scheduled jobs)
            ├── postgres     (volume-persisted, cron pg_dump)
            ├── redis        (AOF persistence off for cache-only use)
            └── minio        (dev) / R2 (prod object storage)
```

- Local dev: Docker Compose with identical service graph.
- Environments: `local` → `staging` (optional, same compose) → `production`.
- Secrets: `.env` files on server (never in Git), `.env.example` committed
  with placeholders.
- Backups: nightly `pg_dump` + offsite copy; restore rehearsed in
  Phase 18/19 (`BACKUP_AND_RECOVERY.md`).
- Scale path: vertical first → split read replica / managed PG → object
  storage CDN. Architecture keeps these as config changes, not rewrites.
- CI/CD: GitHub Actions — lint (ruff), tests, build, deploy on merge;
  Flutter builds in Phase 10+.

## 11. Observability

- Structured JSON logs (request id, user id, tenant id) → file/stdout →
  collected centrally later.
- Sentry for exception tracking (backend + Flutter).
- Health endpoints: `/healthz` (liveness), `/readyz` (DB + Redis checks).
- OpenTelemetry: adopt at Phase 19 if needed — not a Phase 1 requirement.

## 12. Approved Project Structure (repository root)

```
mathtricks/
├── README.md
├── PROJECT_VISION.md
├── PROJECT_DECISIONS.md
├── PHASE_PROGRESS.md
├── SYSTEM_ARCHITECTURE.md          ← this file
├── OFFLINE_SYNC_DESIGN.md
├── (Phase 2: DATABASE_SCHEMA.md, ER diagram)
├── (Phase 3: backend/, docker-compose.yml, .env.example, …)
├── (Phase 10: app/ — Flutter project)
└── (later: docs/ guides per spec §22)
```

**Phase 1 creates documentation only.** Application code begins at Phase 3
with explicit approval.

## 13. Out of Scope for Phase 1

- Any application code, migrations, or environment setup (Phases 2–3).
- Exact ER design (Phase 2).
- Exact Dart package pins (Phase 10, via pub resolution).
- Provider-specific deployment runbook (Phase 19).
