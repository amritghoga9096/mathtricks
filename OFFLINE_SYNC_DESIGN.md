# OFFLINE SYNC DESIGN

**Document status:** Phase 1 — architecture-level design (API contracts
finalised in Phase 9 implementation)
**Last updated:** 2026-12-08
**Companion docs:** `SYSTEM_ARCHITECTURE.md`, `PROJECT_VISION.md`

---

## 1. Principles

1. Offline-first is a product requirement, not a feature — the app is
   designed offline-first, online-enhanced.
2. **PostgreSQL is the final authority** for progress, unlocks and all
   valuable rewards. Local state can be *provisional*, never *confirmed*.
3. Every client-originated event carries an **idempotency key**; the server
   must process each key exactly once.
4. Never silently overwrite newer progress; never destroy attempt history.
5. Sync must be safe across app restarts, interrupted transfers and
   multiple devices.

## 2. Local Storage (Flutter — Drift/SQLite)

Two strictly separated stores:

| Store | Contents | Mutability |
|---|---|---|
| **Content cache** | downloaded categories, topics, questions, explanations, level configs, content versions | server-owned; replaced by downloads; never edited by client |
| **User progress store** | local attempts, provisional XP/coins, pending sync events, prefs, last sync watermark | client-appended; server reconciles |

- Schema versioned with Drift migrations; integrity checked on startup.
- Auth tokens in `flutter_secure_storage` (platform keystore/keychain),
  never in SQLite.
- Downloaded content rows carry `content_version` so the client can detect
  staleness without network.

## 3. Content Download Packages

- Server pre-packages content per category/topic into versioned **download
  bundles** (JSON manifest + payload, gzip) served from object storage via
  **signed, expiring URLs**.
- Manifest: package id, content_version, checksum (SHA-256), size, item
  counts.
- Client verifies checksum before committing to the content cache;
  interrupted downloads resume or restart safely (never half-committed).
- Updates: client compares local `content_version` vs server manifest
  (when online) → delta or full re-download per package size.

## 4. Event Model (client → server)

Every offline-generated action becomes an **event** in a local queue:

```
SyncEvent {
  event_id: UUID          # generated client-side = idempotency key
  user_id: UUID
  type: ATTEMPT | PROGRESS | PREFERENCE | ANALYTIC | REWARD_ACK | ...
  payload: JSON           # type-specific
  client_timestamp: when the action happened offline
  seq: monotonic int      # per-device ordering
  attempts: int           # retry count
  status: pending | in_flight | acked | rejected
}
```

### Supported event types (MVP)

- `ATTEMPT` — question answers, session results (answers, timings, scores)
- `PROGRESS` — level/practice progress deltas (provisional)
- `ANALYTIC` — permitted analytics events (queued offline, §9.7 of spec)
- `PREFERENCE` — user settings changes

### Endpoint sketch (contracts finalised in Phase 9)

- `POST /api/v1/sync/events` — batch submit; **Idempotency-Key = event_id**
  (server dedupes on `(user_id, event_id)` unique constraint)
- `GET  /api/v1/sync/status` — watermark, pending count, server time
- `GET  /api/v1/sync/changes?since=<watermark>` — server-side progress,
  unlocks, reward confirmations, content version updates
- `POST /api/v1/content/download-ticket` — signed manifest/URL issuance

## 5. Sync Engine (client)

```
connectivity restored / app foreground / manual "Sync now"
        │
        ▼
1. drain pending events (ordered by seq, capped batch size)
2. POST batch with idempotency keys
3. server processes → per-event results {acked | rejected(reason) | duplicate}
4. acked  → delete from queue
   rejected → quarantine + surface to user/support (never infinite retry)
   duplicate → treat as acked (already processed earlier)
5. GET changes since watermark → apply server truth (unlocks, rewards)
6. update last_sync_at; expose in UI
```

- **Exponential backoff** with jitter on network/server failures
  (1s → 2s → 4s → … cap 5 min); retries survive restart (queue is in
  SQLite, not memory).
- Partial batch failure: per-event results; failed events retried, acked
  ones removed — no full-batch reprocessing.
- Single-flight lock: only one sync runs at a time (prevents duplicate
  in-flight batches).

## 6. Conflict Resolution Rules

| Scenario | Rule |
|---|---|
| Same event submitted twice | Server unique-constraint on `event_id` → second submission returns `duplicate` (success). **No double rewards.** |
| Two devices, same level | Attempts are immutable records — both kept. Completion aggregates via server calculation (best-score/max-accuracy rules configurable). |
| Offline progress vs server | Server recomputes from accepted attempts; local values may differ until sync — UI shows **provisional** styling until confirmed. |
| Out-of-order events | Server applies per-user monotonic `seq` checks; older-seq events for the same resource are accepted as history but cannot regress confirmed state. |
| Clock skew | `client_timestamp` stored for audit; server `processed_at` used for all reward/streak/limit decisions (server time wins). |
| Content changed while offline | Old attempts still valid (attempt references content_version at attempt time); rewards computed by current server rules. |
| Streak/limit conflicts | Server-authoritative daily limits — client never grants beyond acknowledged server state. |

## 7. Provisional vs Confirmed Progress

- Local progress → shown with a subtle "sync pending" indicator when the
  watermark doesn't cover it.
- After sync, server response replaces provisional values with confirmed
  ones; UI transitions (no data loss, no flicker loops).
- Newly unlocked levels: playable offline if their content is downloaded;
  the unlock becomes **server-confirmed** after sync.

## 8. Reward Security (offline dimension)

- Client may *predict* XP/coins locally for UX; server recomputes from
  attempt facts + gamification rules at ingest.
- Ledger rows are append-only with `(user_id, event_id)` uniqueness —
  replay cannot mint duplicate rewards.
- Rewarded-ad grants: **server-side verification only** (no offline path
  exists for granting ad rewards).
- Suspicious patterns (impossible speeds, answer-perfect storms, replay
  signatures) → risk flags, reward quarantine, audit entries.

## 9. Sync Status Surface (UI requirements)

- Online / offline / syncing indicator (global).
- "Last synced: <time>" in profile/settings.
- Pending-events count when non-zero; failed/quarantined state with
  support-friendly message (never a raw error).
- Content staleness badge per downloaded category when server version is
  newer.

## 10. Testing Matrix (Phase 12/18 gates)

1. Fresh install, no internet.
2. Login → disconnect → offline practice.
3. Progress survives app restart / device restart.
4. Reconnect → auto-sync → verified in DB.
5. Duplicate sync submission → single reward.
6. Failed sync → backoff → eventual success.
7. Two devices, same content → no lost attempts, correct aggregate.
8. Interrupted content download → resume, checksum verified.
9. Low storage → graceful refusal, no corruption.
10. Content version bump → delta update path.
11. Logout/account switch → queues isolated per user.
12. Server rule change between attempt and sync → server rules win,
    history preserved.

**Offline acceptance criteria (from master spec §9.8) are not considered
met until items 1–12 pass with automated coverage of 4–7.**

## 11. What is intentionally NOT offline

- Payment/purchase flows (platform policy).
- Rewarded-ad grant issuance (server verification mandatory).
- Leaderboard freshness (may show cached snapshot, labelled).
- Account registration / password reset.
- Content downloads themselves (obviously).

---

## 12. Phase 9 — Finalised server contracts (implemented)

The §4 endpoint sketches are now real (D-036 scope, D-037 defaults):

### POST /api/v1/sync/events
```json
{ "device_id": "phone-1",
  "events": [ { "event_id": "<uuid>", "type": "ATTEMPT|PROGRESS|PREFERENCE|ANALYTIC",
                "seq": 1, "client_timestamp": "<iso>", "payload": { ... } } ] }
```
- 1–100 events per batch; Bearer auth; **idempotent per event_id** —
  resubmission returns `{status:"duplicate", previous_status, result}`
  (existing row wins, never reprocessed).
- Per-event results: `{event_id, status: "processed|rejected|quarantined",
  result|reason}` — one bad event never fails the batch.
- ATTEMPT payload: `{session:{id,mode,level_id?,node_id?,complete},
  question_id, answer_raw, time_spent_ms?}` — server creates the
  client-id session (source=offline), re-validates scope/publishing,
  records the attempt (`source=offline`), and when `complete=true`
  runs the SAME completion + streak + reward engines as the online
  API. Completion criteria are server-authoritative
  (`completion_error` when unmet; attempt history is kept).
- PREFERENCE allowlist (D-037): `timezone` (IANA), `preferred_language`
  (pattern), `settings` (shallow merge). PROGRESS is stored as history
  only — numbers are never trusted (§6); ANALYTIC is stored.
- Quarantine: `rejected`/`quarantined` rows persist in `sync_events`
  with reasons (§9.1 statuses).

### GET /api/v1/sync/status
`{server_time, counts{received,processed,rejected,quarantined},
devices[{device_id,last_seq,last_sync_at,server_watermark}]}` —
`last_seq` is the monotonic max per (user, device) (`sync_state` §9.2).

### GET /api/v1/sync/changes?since=<watermark>
Full per-user snapshot (D-037): `{server_time, watermark, since,
levels[...with unlocked/completed flags...], unlocked_level_ids,
rewards{balances, streak, badges, achievements},
content_versions{nodes[{id,content_version}], questions[...]}}`.
`since` is echoed (client watermark); deltas are a later optimisation.

**Deferred (later phases):** `POST /content/download-ticket` (needs
object storage), Flutter client sync engine, per-device seq enforcement.
