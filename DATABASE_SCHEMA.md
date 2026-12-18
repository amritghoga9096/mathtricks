# DATABASE SCHEMA

**Document status:** Phase 2 — Database Design (no implementation; Alembic
setup happens in Phase 3)
**Last updated:** 2026-12-08
**Source of truth:** PostgreSQL 18 (D-012). Redis is never durable.
**Companion docs:** `SYSTEM_ARCHITECTURE.md` §6, `OFFLINE_SYNC_DESIGN.md`

---

## 0. Global Conventions

| Rule | Decision |
|---|---|
| Primary keys | `UUID` (app-generated, uuidv7-style time-ordered — better index locality than v4, native `uuidv7()` available in PG 18) |
| Timestamps | `TIMESTAMPTZ` everywhere; `created_at`, `updated_at` on mutable tables |
| Tenancy | Every tenant-owned table has `organization_id UUID NULL` — `NULL` = platform-owned (D-004). FK → `organizations(id)` |
| Language | `language TEXT NOT NULL DEFAULT 'en'` on translatable content (D-009); i18n tables ready but unused in MVP |
| Money | `BIGINT` minor units (paise) — never floats |
| Booleans | `BOOLEAN NOT NULL DEFAULT …` with CHECK where useful |
| Enums | Postgres `ENUM` **only** for closed, stable sets; otherwise lookup tables or CHECK on text (avoids painful enum migrations) |
| Soft delete | `deleted_at TIMESTAMPTZ NULL` only for user-facing content needing history; most operational tables hard-delete or status-transition |
| Append-only | Ledger, audit, analytics, sync-event tables: **no UPDATE of numeric/history columns** (corrections = new rows) |
| JSONB | Used for: flexible rule configs, question answer/option payloads, event payloads, settings — always with service-layer Pydantic validation |
| Constraints | FKs `ON DELETE` explicitly chosen per table; CHECK constraints for invariants (e.g., `delta` rules in ledgers) |
| Migrations | Alembic only. No manual DDL in any environment. Expand→contract for breaking changes |

---

## 1. Entity Relationship Overview

```mermaid
erDiagram
    organizations ||--o{ org_members : has
    org_members }o--|| users : joins
    users ||--o{ refresh_tokens : owns
    users ||--o{ user_roles : has
    roles ||--o{ user_roles : grants
    roles ||--o{ role_permissions : has
    permissions ||--o{ role_permissions : defines

    organizations ||--o{ content_nodes : owns
    content_nodes |o--o{ content_nodes : "parent (tree)"
    content_nodes ||--o{ questions : contains
    questions ||--o{ question_versions : versions
    questions ||--o{ attempts : answered_in
    practice_sessions ||--o{ attempts : collects
    users ||--o{ practice_sessions : starts
    users ||--o{ attempts : produces

    levels |o--|| content_nodes : anchored_to
    levels ||--o{ level_prerequisites : requires
    levels ||--o{ user_level_progress : tracked_in
    users ||--o{ user_level_progress : has
```

```mermaid
erDiagram
    users ||--o{ xp_ledger : earns
    users ||--o{ coin_ledger : earns
    users ||--o{ user_badges : holds
    badges ||--o{ user_badges : defines
    users ||--o{ user_achievements : unlocks
    achievements ||--o{ user_achievements : defines
    users ||--o{ user_streaks : maintains
    mission_templates ||--o{ user_missions : instantiates
    users ||--o{ user_missions : progresses
    challenge_templates ||--o{ user_challenges : instantiates
    users ||--o{ user_challenges : participates
    leaderboard_snapshots ||--o{ leaderboard_entries : contains
    users ||--o{ leaderboard_entries : ranks_in

    subscription_plans ||--o{ user_subscriptions : sold_as
    users ||--o{ user_subscriptions : holds
    products ||--o{ purchases : sold_as
    users ||--o{ purchases : makes
    ad_placements ||--o{ ad_events : receives
    users ||--o{ ad_events : generates
```

```mermaid
erDiagram
    users ||--o{ sync_events : queues
    users ||--o{ sync_state : tracks
    content_nodes ||--o{ content_packages : packed_into
    cms_pages ||--o{ cms_blocks : composed_of
    users ||--o{ notification_sends : receives
    notification_templates ||--o{ notification_sends : generates_from
    audit_logs }o--|| users : actor
    analytics_events }o--|| users : subject
    media_assets }o--o{ content_nodes : illustrates
```

---

## 2. Identity, Access & Tenancy

### 2.1 `users`
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | uuidv7 |
| email | CITEXT UNIQUE NULL | case-insensitive; nullable for phone-less? — MVP: required at signup |
| password_hash | TEXT NULL | Argon2id; NULL for OAuth-only users |
| display_name | TEXT NOT NULL | |
| avatar_url | TEXT NULL | |
| status | TEXT CHECK (`active`,`suspended`,`deleted`) | |
| email_verified_at | TIMESTAMPTZ NULL | |
| preferred_language | TEXT DEFAULT 'en' | |
| timezone | TEXT DEFAULT 'Asia/Kolkata' | server-time decisions use UTC regardless |
| locale prefs / settings | JSONB DEFAULT '{}' | non-sensitive preferences |
| organization_id | UUID NULL FK | primary org affiliation (tenant students) |
| created_at / updated_at | TIMESTAMPTZ | |
| deleted_at | TIMESTAMPTZ NULL | account deletion (anonymisation workflow in Phase 4) |

Indexes: `UNIQUE(email)`, `(organization_id)`, `(status)` partial where hot.

### 2.2 `user_identities` (OAuth)
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| user_id | FK users | |
| provider | TEXT (`google`,`apple`) | |
| provider_subject | TEXT | unique per provider |
| provider_email | TEXT NULL | |
| raw_claims | JSONB | for audit/debug |
| created_at | TIMESTAMPTZ | |

`UNIQUE(provider, provider_subject)` — link OAuth account to existing email user in Phase 4 flow.

### 2.3 `refresh_tokens` (hashed, rotating)
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| user_id | FK users | |
| family_id | UUID | token family for rotation + reuse detection |
| token_hash | TEXT | SHA-256 of opaque token — plaintext never stored |
| expires_at | TIMESTAMPTZ | |
| revoked_at | TIMESTAMPTZ NULL | reuse of revoked token ⇒ revoke whole family |
| used_at | TIMESTAMPTZ NULL | single-use rotation |
| device_info | JSONB NULL | user-agent, platform |
| created_at | TIMESTAMPTZ | |

Indexes: `(user_id)`, `(family_id)`, partial on active (`revoked_at IS NULL`).

### 2.3a `mfa_used_steps` (single-use TOTP, D-101)
| Column | Type | Notes |
|---|---|---|
| user_id | UUID PK | part of the key on purpose — MFA belongs to an account, not a tenant |
| step | BIGINT PK | unix seconds ÷ 30; the same code is only ever accepted once |
| created_at | TIMESTAMPTZ | pruned by age |

Claiming a step is an INSERT on the composite primary key, so "this code was
already used" is decided by the database and holds across workers. No RLS: the
check runs before any tenant is resolved. Written by
`app/modules/auth/mfa.py`, the single implementation both MFA entry points use.

### 2.4 `roles` / `permissions` / `role_permissions` / `user_roles`
- `roles`: id, `key` UNIQUE (`platform_super_admin`, `platform_admin`,
  `org_owner`, `org_admin`, `teacher`, `manager`, `student`), name,
  `scope` (`platform`|`organization`), is_system BOOLEAN, description.
  (Definitions configurable — spec §14.)
- `permissions`: id, `key` UNIQUE (e.g. `content.manage`, `users.suspend`,
  `rewards.configure`, `secrets.manage`), description.
- `role_permissions`: (role_id, permission_id) PK.
- `user_roles`: (user_id, role_id, organization_id NULL) PK —
  `organization_id` set for org-scoped role grants; NULL = platform scope.

Indexes: composite PKs as natural keys; `(user_id)`.

### 2.5 `organizations` (schema present from day one; features = Phase 17)
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| name, slug | TEXT | slug UNIQUE |
| branding | JSONB | logo, colors (phase 17) |
| status | TEXT (`active`,`suspended`,`trial`) | |
| plan_id | FK subscription_plans NULL | tenant subscription |
| settings | JSONB | org config |
| created_at / updated_at | TIMESTAMPTZ | |

### 2.6 `org_members`
(organization_id, user_id, role_id, status, invited_by, joined_at) —
`UNIQUE(organization_id, user_id)`.

---

## 3. Mathematics Content Engine

### 3.1 `content_nodes` — flexible hierarchy (D-015)
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| parent_id | UUID NULL FK → content_nodes | NULL = root |
| type | TEXT CHECK (`category`,`subcategory`,`topic`,`subtopic`) | extensible via CHECK update |
| slug | TEXT | unique per (parent, type) |
| title | TEXT NOT NULL | |
| description | TEXT NULL | |
| content | JSONB NULL | rich blocks: instructions, formulas, shortcuts, examples (schema-validated) |
| media_ids | UUID[] / join table | images |
| difficulty | TEXT CHECK (`beginner`,`intermediate`,`advanced`,`expert`) | |
| estimated_minutes | INT NULL | |
| display_order | INT NOT NULL DEFAULT 0 | admin reorder |
| status | TEXT CHECK (`draft`,`published`,`archived`) | publish/unpublish |
| language | TEXT DEFAULT 'en' | |
| content_version | INT NOT NULL DEFAULT 1 | bump on any published change |
| organization_id | UUID NULL FK | platform content = NULL |
| metadata | JSONB DEFAULT '{}' | free-form admin config |
| created_by / updated_by | FK users | audit |
| created_at / updated_at / deleted_at | TIMESTAMPTZ | |

Indexes:
- `UNIQUE(parent_id, slug)` (NULLS NOT DISTINCT for root)
- `(organization_id, status, type)`
- `(parent_id, display_order)`
- GIN on `metadata` only if queried (defer until needed)

### 3.2 `questions`
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| node_id | FK content_nodes | topic/subtopic anchor |
| type | TEXT CHECK (`mcq`,`numeric`,`true_false`,`missing_number`,`calc_challenge`) | |
| statement | TEXT NOT NULL | |
| answer | JSONB NOT NULL | type-specific spec: numeric `{value, tolerance, unit}`, mcq `{option_ids}`, etc. — validated by Pydantic per `type` |
| options | JSONB NULL | ordered array `[{key, text}]` for mcq/missing_number |
| explanation | TEXT NULL | |
| hint | TEXT NULL | |
| difficulty | TEXT CHECK | |
| time_limit_seconds | INT NULL | timed questions |
| marks | INT NOT NULL DEFAULT 1 | scoring rules in `scoring` JSONB if complex |
| scoring | JSONB DEFAULT '{}' | speed bonus, partial credit config |
| status | TEXT CHECK (`draft`,`published`,`archived`) | |
| language | TEXT DEFAULT 'en' | |
| content_version | INT DEFAULT 1 | |
| organization_id | UUID NULL FK | |
| source | TEXT (`manual`,`import`) | import provenance |
| metadata | JSONB | tags, exam relevance |
| created_by / updated_by | FK users | |
| created_at / updated_at / deleted_at | TIMESTAMPTZ | |

Indexes: `(node_id, status, difficulty)`, `(organization_id, status)`,
`(type)`, GIN on `metadata` for tag search, optional GIN trigram on
`statement` for admin search (pg_trgm — shipped D-154, availability-
conditional: created where the extension exists, skipped where it does not).

### 3.3 `question_versions` (version history)
(question_id, content_version, snapshot JSONB, changed_by, changed_at) —
`UNIQUE(question_id, content_version)`. Snapshot = full row at publish time.
Same pattern applies to `content_nodes` via `content_node_versions`
(node_id, content_version, snapshot, changed_by, changed_at).

### 3.4 `content_packages` (offline downloads — OFFLINE_SYNC_DESIGN §3)
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| root_node_id | FK content_nodes | category/topic package |
| content_version | INT | |
| storage_key | TEXT | object-storage path |
| checksum_sha256 | TEXT | |
| size_bytes | BIGINT | |
| item_counts | JSONB | nodes/questions counts |
| status | TEXT (`building`,`ready`,`stale`) | rebuilt by Celery on content change |
| built_at | TIMESTAMPTZ | |

`UNIQUE(root_node_id, content_version)`.

---

## 4. Levels, Practice & Attempts

### 4.1 `levels`
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| node_id | FK content_nodes | which topic/category this level covers |
| name, description | TEXT | |
| display_order | INT | sequential unlocking uses configured rules, not just order |
| question_count | INT | sampled per attempt |
| time_limit_seconds | INT NULL | |
| min_accuracy_pct | INT CHECK 0–100 | |
| min_passing_score | INT | |
| required_attempts | INT DEFAULT 1 | |
| max_retries | INT NULL | NULL = unlimited |
| xp_reward / coin_reward | BIGINT | validated server-side |
| badge_id | FK badges NULL | |
| unlock_rule | JSONB | `{"mode":"prerequisites","levels":[...]}` or `{"mode":"score","level_id":..,"min_score":..}` — extensible |
| availability | TEXT (`always`,`scheduled`) | |
| status | TEXT (`draft`,`published`) | |
| organization_id | UUID NULL FK | |
| content_version | INT DEFAULT 1 | level config versioned like content |
| created_at / updated_at | TIMESTAMPTZ | |

Indexes: `(node_id, display_order)`, `(organization_id, status)`.

### 4.2 `level_prerequisites`
(level_id, prereq_level_id) PK — CHECK (level_id <> prereq_level_id).
Cycles prevented at service layer + startup validation.

### 4.3 `practice_sessions`
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| user_id | FK users | |
| mode | TEXT (`level`,`free`,`sprint`,`daily_challenge`) | hybrid loop (D-002) |
| level_id | FK levels NULL | |
| node_id | FK content_nodes NULL | free-practice anchor |
| started_at / ended_at | TIMESTAMPTZ | |
| status | TEXT (`in_progress`,`completed`,`abandoned`) | |
| total_questions / answered | INT | |
| correct_count | INT | |
| score | INT | |
| duration_ms | BIGINT | |
| source | TEXT (`online`,`offline`) | offline sessions sync later |
| organization_id | UUID NULL FK | denormalized for tenant reports |
| created_at | TIMESTAMPTZ | |

Indexes: `(user_id, started_at DESC)`, `(mode, started_at)`,
`(organization_id, started_at)`.

### 4.4 `attempts` (immutable attempt history)
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| event_id | UUID NOT NULL | client idempotency key (sync) |
| user_id | FK users | |
| session_id | FK practice_sessions NULL | |
| question_id | FK questions | |
| answer_given | JSONB | as submitted |
| is_correct | BOOLEAN NULL | NULL until server validation |
| time_spent_ms | BIGINT | |
| answered_at | TIMESTAMPTZ | client action time |
| client_timestamp | TIMESTAMPTZ | offline clock (audit) |
| processed_at | TIMESTAMPTZ | server ingest time — used for limits/streaks |
| source | TEXT (`online`,`offline`) | |
| content_version | INT | question version at attempt time |
| validation_status | TEXT (`accepted`,`rejected`,`quarantined`) | fraud checks |
| organization_id | UUID NULL FK | |

Constraints/indexes:
- `UNIQUE(user_id, event_id)` — **duplicate-sync guard** (OFFLINE_SYNC_DESIGN §5)
- `(user_id, answered_at)`, `(question_id)`, `(session_id)`
- CHECK: `answered_at <= processed_at + skew allowance` (loose; clock-skew handled per conflict rules)

### 4.5 `user_level_progress`
(user_id, level_id) PK, status (`locked` not stored — derived; stored:
`in_progress`,`completed`), attempts_count, best_score, best_accuracy_pct,
completed_at, confirmed BOOLEAN (server-confirmed vs provisional display),
updated_at.
Indexes: `(user_id, status)`.

---

## 5. Gamification (append-only ledgers — spec §7)

### 5.1 `xp_ledger` / `coin_ledger` (identical shape)
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| user_id | FK users | |
| delta | BIGINT NOT NULL | positive earn, negative spend (coin only) |
| balance_after | BIGINT NOT NULL | running balance (denormalized, consistency-checked) |
| reason | TEXT (`level_complete`,`practice`,`streak`,`mission`,`ad_reward`,`purchase`,`correction`) | |
| source_type | TEXT (`attempt`,`session`,`achievement`,`admin`,`system`) | |
| source_id | UUID | id of the source record |
| event_id | UUID NULL | sync/reward idempotency |
| organization_id | UUID NULL FK | |
| created_at | TIMESTAMPTZ | never updated |

Indexes/constraints:
- `UNIQUE(event_id)` WHERE event_id IS NOT NULL — **no double rewards**
- `(user_id, created_at DESC)`
- CHECK: xp `delta > 0` (earn-only; corrections = `reason='correction'` row — explicit allowlist for negative xp if ever needed); coins allow negative on spend reasons only (enforced via CHECK on reason list).

### 5.2 `badges` / `user_badges`
- `badges`: id, key UNIQUE, name, description, icon_url, tier, condition
  JSONB (`{"type":"streak_days","value":7}`), status, display_order,
  organization_id NULL.
- `user_badges`: (user_id, badge_id, awarded_at, event_id UNIQUE NULL) PK.

### 5.3 `achievements` / `user_achievements`
Same pattern: definition table with machine-readable `condition` JSONB
(evaluated server-side by gamification service), grant table with
`UNIQUE(user_id, achievement_id)` + `event_id` for idempotency.

### 5.4 `user_streaks`
(user_id) PK, current_daily INT, longest_daily INT, current_weekly INT,
last_activity_date DATE (server date), updated_at.
Streak decisions use `processed_at` server time only (conflict rules).

### 5.5 `mission_templates` / `user_missions`
- Templates: id, key, title, description, period (`daily`,`weekly`),
  condition JSONB, xp/coin rewards, schedule config, status,
  organization_id NULL.
- user_missions: (user_id, mission_id, period_start DATE, period_end DATE)
  PK, progress JSONB, completed_at, reward_event_id UNIQUE NULL.

### 5.6 `challenge_templates` / `user_challenges`
Daily/weekly/timed challenges: templates with schedule windows;
participation rows with score, rank, completed_at, reward_event_id.

### 5.7 `leaderboard_snapshots` / `leaderboard_entries`
- Snapshots: id, board key (`daily_xp`,`weekly_accuracy`,…), period_start,
  period_end, generated_at (Celery beat job).
- Entries: (snapshot_id, user_id) PK, rank INT, value BIGINT, display fields
  (name, avatar) denormalized. Redis holds hot reads; Postgres persists
  history for fairness/audit.

---

## 6. Monetization (schema ready; features phased per D-006)

### 6.1 Subscriptions
- `subscription_plans`: id, name, description, duration_days, price_minor
  BIGINT, currency DEFAULT 'INR', trial_days, features JSONB, platforms
  JSONB (play/appstore/web), status, display_order, organization_id NULL,
  created_at/updated_at.
- `coupons`: id, code UNIQUE, discount_type (`percent`,`flat`),
  discount_value, max_redemptions, redeemed_count, expires_at, status.
- `user_subscriptions`: id, user_id, plan_id, provider (`google`,`apple`,
  `razorpay`), provider_subscription_id, status (`trialing`,`active`,
  `past_due`,`expired`,`cancelled`), started_at, current_period_end,
  cancel_at_period_end BOOLEAN, raw_latest_receipt JSONB NULL,
  created_at/updated_at.
  `UNIQUE(provider, provider_subscription_id)`.
- `subscription_entitlements`: (user_id, entitlement_key, valid_until,
  source) — derived cache; recomputable from source rows.

### 6.2 Digital products
- `products`: id, name, slug UNIQUE, description, cover_media_id FK,
  price_minor BIGINT, discount_minor DEFAULT 0, category node FK NULL,
  file_media_id FK, status, visibility JSONB, organization_id NULL.
- `purchases`: id, user_id, product_id, provider, provider_order_id,
  amount_minor, currency, status (`created`,`paid`,`refunded`,`failed`),
  verified_at, raw_payload JSONB, created_at.
  `UNIQUE(provider, provider_order_id)` — webhook idempotency.
- Authorized downloads: short-lived signed URLs minted per purchase check
  (no direct file URLs in DB responses).

### 6.3 Advertisements
- `ad_placements`: id, key UNIQUE (`home_banner`,`level_interstitial`,
  `sprint_rewarded`…), network (`admob`,`web_network`), format
  (`banner`,`interstitial`,`rewarded`), platform, ad_unit_id (non-secret),
  enabled BOOLEAN, frequency JSONB (`{"max_per_session":1,
  "cooldown_minutes":10}`), config JSONB, updated_at.
- `ad_events`: id, user_id, placement_id, impression/click/reward type,
  session_id NULL, provider_event_id, client_timestamp, processed_at,
  verification_status (`pending`,`verified`,`rejected`), payload JSONB.
  `UNIQUE(placement_id, provider_event_id)` where provided — **server-side
  rewarded-ad verification** writes `reason='ad_reward'` into coin/xp
  ledgers only after verification.

---

## 7. CMS, Website & SEO (Phase 14/15 features, schema now)

- `cms_pages`: id, slug UNIQUE, title, template, status
  (`draft`,`published`,`scheduled`), publish_at NULL, language DEFAULT
  'en', seo JSONB (title, description, canonical, og_*, robots,
  schema_markup), created_by, created_at/updated_at.
- `cms_blocks`: id, page_id FK, block_type (`hero`,`features`,`faq`,
  `pricing`,`rich_text`,`banner`,`image`), content JSONB, display_order,
  status. Bounded dynamic content — static Flutter UI not remote-editable
  (spec §12.3).
- `blog_posts`: id, slug UNIQUE, title, excerpt, body_md, cover_media_id,
  status, published_at, seo JSONB, tags TEXT[], author_id FK.
- `faqs`: id, page_id FK NULL, question, answer, display_order, status.
- `nav_items`: id, location (`header`,`footer`), label, url, page_id FK
  NULL, display_order, status.
- `redirects`: id, from_path UNIQUE, to_path, status_code INT CHECK
  (301,302,307,308), active BOOLEAN.
- `media_assets`: id, storage_key UNIQUE, kind (`image`,`pdf`,`audio`,
  `lottie`,`other`), mime, bytes, checksum, width/height NULL, uploaded_by,
  created_at. Object storage holds bytes; DB holds metadata + authz.

---

## 8. Notifications, Analytics, Audit (schema now; features phased)

- `notification_templates`: id, key UNIQUE, channel (`push`,`in_app`,
  `email`), title_template, body_template, locale DEFAULT 'en', status.
- `notification_sends`: id, user_id, template_id FK NULL, channel,
  title, body, status (`queued`,`sent`,`failed`,`read`), scheduled_at,
  sent_at, error NULL, dedupe_key NULL UNIQUE, created_at.
- `analytics_events`: id, user_id NULL, session_id NULL, event_name,
  props JSONB, occurred_at, received_at, organization_id NULL, device
  context JSONB. Append-only; partitioned by month **when volume demands**
  (start unpartitioned, add `PARTITION BY RANGE` in a later migration —
  documented, not premature).
- `audit_logs`: id, actor_user_id NULL, actor_ip, action, entity_type,
  entity_id, before JSONB NULL, after JSONB NULL, request_id, created_at.
  Append-only, no UPDATE/DELETE grants for app role.

---

## 9. Offline Sync (OFFLINE_SYNC_DESIGN implementation tables)

### 9.1 `sync_events`
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | server row id |
| event_id | UUID NOT NULL | client idempotency key |
| user_id | FK users | |
| seq | BIGINT NOT NULL | per-device monotonic |
| device_id | TEXT | |
| type | TEXT (`ATTEMPT`,`PROGRESS`,`ANALYTIC`,`PREFERENCE`) | |
| payload | JSONB NOT NULL | |
| client_timestamp | TIMESTAMPTZ | |
| status | TEXT (`received`,`processed`,`rejected`,`quarantined`) | |
| result | JSONB NULL | per-event response detail |
| received_at / processed_at | TIMESTAMPTZ | |

`UNIQUE(user_id, event_id)` — duplicate submission returns existing result.
Indexes: `(user_id, status, received_at)`, `(user_id, seq)`.

### 9.2 `sync_state`
(user_id, device_id) PK, last_seq BIGINT, last_sync_at TIMESTAMPTZ,
server_watermark TIMESTAMPTZ, client_state JSONB (retries etc.).

---

## 10. Platform Administration

- `feature_flags`: id, key UNIQUE, enabled BOOLEAN, rollout_pct INT
  DEFAULT 100, rules JSONB (targeting), description, updated_by,
  updated_at. Evaluated server-side; responses include flag state for
  clients (never trust client-side-only evaluation for security-relevant
  flags).
- `integration_secrets` (Secrets Vault — spec §13):
  id, key UNIQUE (e.g. `razorpay_key`,`smtp_password`),
  ciphertext BYTEA NOT NULL, nonce BYTEA NOT NULL, algo TEXT
  ('AES-256-GCM'), key_version INT, status (`configured`,`disabled`),
  rotated_at, updated_by, created_at, updated_at.
  **Plaintext never stored/displayed; master key lives in env/KMS only.**
  Audit via `audit_logs` on every write.
- `system_settings`: key PK, value JSONB, updated_by, updated_at —
  admin-managed global config (no source edits).
- `store_listings`: id, platform (`play`,`appstore`), version_name,
  release_notes, short_description, full_description, keywords, status,
  language DEFAULT 'en', updated_at.
- `store_assets`: id, listing_id FK, kind (`screenshot`,`feature_graphic`,
  `icon`,`promo`), device (`phone`,`tablet`,`tv`), width, height, locale,
  media_id FK, release_tag NULL.

---

## 11. Indexing & Performance Summary

- All FK columns indexed (explicitly listed above or via FK index policy
  enforced in review).
- Composite indexes matched to hottest query patterns:
  attempts `(user_id, answered_at DESC)`, sessions
  `(user_id, started_at DESC)`, content `(organization_id, status, type)`.
- Partial indexes for active rows: refresh tokens, published content,
  pending sync events.
- `pg_trgm` (extension) for admin full-text search on questions — migration
  `0017` creates extension + GIN index where available (D-154); the embedded
  test bundle has no contrib and skips by design.
- Leaderboards: Redis sorted sets hot path; Postgres snapshots historical.
- Connection pooling: PgBouncer **only if** container count grows — start
  with SQLAlchemy pool settings (documented, not premature).
- ANALYZE/vacuum defaults first; revisit after real load (Phase 18).

## 12. Row-Level Security (defense-in-depth)

- Enable RLS on tenant-owned tables (`content_nodes`, `questions`,
  `levels`, `attempts`, `practice_sessions`, ledgers, etc.).
- Policies keyed by `organization_id` using a session GUC set per request
  by the app (`SET LOCAL app.organization_id`, platform NULL handled by
  explicit policy branch).
- Application repository scoping remains the **primary** mechanism; RLS is
  the safety net. Phase 18 includes cross-tenant attack tests.

## 13. Alembic Migration Strategy (implements in Phase 3)

1. `alembic init` with naming conventions for constraints
   (`ix_`, `uq_`, `ck_`, `fk_`, `pk_`) — required for stable autogenerate.
2. One environment per DB URL via `.env` (`DATABASE_URL`); `local`,
   `staging`, `production`.
3. Workflow: models in `app/db/models/` → `alembic revision --autogenerate`
   → human review of generated script → run → commit both together.
4. Breaking changes use **expand → contract**: add nullable/ dual-write
   first, backfill, switch reads, drop old in a later migration.
5. Data migrations (seed admin role, default feature flags) live in
   dedicated revisions, idempotent (`IF NOT EXISTS` logic).
6. CI runs `alembic upgrade head` on a scratch Postgres + full test suite.
7. Production deploys: backup → `upgrade head` → verify health; rollback =
   down-grade only when safe, else restore from backup + revert deploy.

## 14. Phase 2 Deliverable Checklist

- [x] ER overview (3 mermaid diagrams)
- [x] Users, auth, roles, organizations (schema-level tenancy D-004)
- [x] Content engine (flexible tree D-015, versions, packages)
- [x] Levels, sessions, attempts (idempotency unique keys)
- [x] Gamification ledgers (append-only, no double rewards)
- [x] Monetization schema (subscriptions, products, ads — features phased)
- [x] CMS/SEO, notifications, analytics, audit
- [x] Offline sync tables
- [x] Admin: feature flags, secrets vault, settings, store listings
- [x] Indexing, RLS, migration strategy

**Not in this phase:** any actual SQL/Python implementation (Phase 3).
