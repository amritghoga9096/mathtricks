# Backup & recovery

Phase 19 (`D-091`). `SYSTEM_ARCHITECTURE.md` §10 asks for "nightly `pg_dump` +
offsite copy; restore rehearsed in Phase 18/19".

Both halves now exist and both were **run**, not just written:

| Concern | Artifact | Status |
|---------|----------|--------|
| Producing backups | `scripts/backup.sh` | run: success, failure, rotation |
| Proving a backup restores | `scripts/restore_rehearsal.sh` | run end to end (D-086) |
| Running that proof on a schedule | `.github/workflows/restore-rehearsal.yml` | nightly cron + on-demand + on change to the scripts (D-146) |
| Rehearsing the backup job's **own artifact** | `scripts/restore_rehearsal.sh --from-latest` / `--from-dump` (D-149) | run in the sandbox: 9/9 scenarios — fresh, corrupt, missing, stale, override, newest-picked, empty dir, unset `BACKUP_DIR` — twice; CI runs all three script modes on every change |
| The application role | `scripts/init-db.sql`, `scripts/grant-app-role.sql` | run (D-089) |

A backup schedule nobody restores is unverified. A restore script with no
schedule never runs. They are deliberately separate jobs — and since D-146 the
second job runs itself: nightly at 03:17 UTC, on `workflow_dispatch`, and on
any push or PR that touches `scripts/**` or the workflow, so an edit nobody
exercised cannot sit behind a green badge.

---

## 1. What is backed up

**Postgres only, and that is a decision, not an oversight.**

| Data | In the database backup? | Why |
|------|------------------------|-----|
| Tenants, users, content, attempts, ledgers, audit log | yes | source of truth |
| Redis (rate-limit counters, leaderboard cache) | **no** | disposable by design; a lost counter resets a throttle, it does not lose a student's work |
| Uploaded files (MinIO/R2) | **no** | object storage keeps its own durability; see §6 |
| Secrets | **no** | they live in `.env`, backed up separately and encrypted |

The rule of thumb: if it cannot be rebuilt from the database, it is not in the
database and needs its own story.

## 2. Running a backup

```bash
export PGHOST=... PGUSER=... PGDATABASE=mathtricks
export BACKUP_DIR=/var/backups/mathtricks
export BACKUP_REMOTE=b2:mathtricks-backups     # optional but strongly advised
./scripts/backup.sh
```

What it does, in order, and why each step is not optional:

1. `pg_dump -Fc` to `*.dump.partial`. Custom format is compressed and can be
   restored table-by-table.
2. **Renames to `.dump` only after `pg_restore --list` succeeds.** `pg_dump`
   creates its output file *before* connecting, so a failed dump leaves an
   empty file behind — and an empty file matching the rotation glob is how
   "14 days of backups" becomes 14 empty files. This was a real bug in the
   first version of the script, found by running it against a database that
   does not exist (0 files left behind now).
3. Warns if the new dump is less than half the previous one. A database that
   silently lost its data still dumps happily.
4. Copies offsite with `rclone` if `BACKUP_REMOTE` is set, and **says loudly
   when it is not** ("backup is LOCAL ONLY").
5. Retention by **count** (`BACKUP_RETENTION`, default 14), newest first.
   Count rather than `find -mtime +7`: date arithmetic deletes things you did
   not expect when the clock or run frequency changes.

## 3. Schedule

`/etc/cron.d/mathtricks-backup`:

```cron
# Nightly at 02:15 UTC, with output to syslog so a silent failure is visible.
15 2 * * *  root  . /etc/mathtricks/backup.env; /opt/mathtricks/scripts/backup.sh 2>&1 | logger -t mathtricks-backup
```

Not `@daily`: pinning the hour means you know when to look.

`/etc/cron.d/mathtricks-rehearsal` (D-149) — this one rehearses **last
night's dump**, the artifact the line above just produced:

```cron
# Nightly at 03:40 UTC: restore the newest production backup into a scratch
# database. BACKUP_DIR comes from backup.env. Fails loudly when backup.sh
# stopped: no dump at all, or one older than 26h (REHEARSAL_MAX_AGE_HOURS).
40 3 * * *  root  . /etc/mathtricks/backup.env; /opt/mathtricks/scripts/restore_rehearsal.sh --from-latest mathtricks_artifact_rehearsal 2>&1 | logger -t mathtricks-rehearsal
```

03:40 sits after the 02:15 backup and after CI's 03:17 rehearsal, so a
failure points at exactly one of the two jobs. The 26-hour freshness gate is
the point of this line: rehearsing a stale dump proves last week's backup,
so a backup cron that died must fail here rather than pass quietly.

**The cron job is not enough on its own.** A backup that has been failing for
a month looks identical to one that works, from the outside. The check that
matters is §4.

## 4. Verifying — the part that is usually skipped

Run the rehearsal **monthly**, and after any migration that touches a tenant
table:

```bash
export PGHOST=... PGUSER=...
./scripts/restore_rehearsal.sh mathtricks mathtricks_restore_rehearsal        # dump the live DB, rehearse it (D-086)
BACKUP_DIR=/var/backups/mathtricks ./scripts/restore_rehearsal.sh --from-latest  # rehearse last night's artifact (D-149)
./scripts/restore_rehearsal.sh --from-dump /path/to/some.dump                 # rehearse one specific file
```

It restores into a **fresh** database and fails unless:
- `pg_restore` succeeded,
- all **12** `tenant_isolation` RLS policies came back,
- the **3** partial indexes came back,
- row counts match for `organizations`, `users`, `content_nodes`,
  `questions`, `attempts`.

Restoring *over* the live database hides dependency-ordering errors because the
objects already exist. An incident restores somewhere else, so that is what the
rehearsal does.

**For an RTO number** (D-150), run the timed drill:

```bash
./scripts/rto_drill.sh 1000000     # rows to synthesize; default 1000000
```

It clones the source database, fills `audit_logs` (no foreign keys, and the
table that actually grows) with near-random rows, runs the normal rehearsal
against it, and prints dump size, per-phase seconds, throughput, and a
linear projection. Every rehearsal — this one and the nightly ones — also
ends with a machine-readable `TIMING mode=... dump_s=... restore_s=...
verify_s=... total_s=... dump_bytes=...` line, so measurements keep arriving
with real data instead of being re-estimated. CI runs a 20 000-row smoke of
the drill so the drill itself cannot rot. The clone needs no live connection
to the source: `CREATE DATABASE ... TEMPLATE` fails loudly (stop the API —
a drill is a planned exercise).

Note the last two checks: a restore that silently dropped RLS would leave a
database that works perfectly and has **no tenant isolation**. `pg_restore`
exiting 0 says nothing about that.

## 5. Recovery procedure (actual incident)

1. **Stop writing.** `docker compose -f docker-compose.prod.yml stop api worker beat`.
   Anything written after this point is lost, so decide that deliberately.
2. **Preserve the broken database.** Rename, do not drop:
   `ALTER DATABASE mathtricks RENAME TO mathtricks_corrupt_20260101`.
   Post-mortems need the corpse.
3. **Create and restore into a new database** — never restore over the old one.
   ```bash
   createdb mathtricks
   pg_restore --no-owner --no-privileges -d mathtricks <backup>.dump
   psql -d mathtricks -f scripts/grant-app-role.sql
   ```
   That last line is required: the grants are not in the dump (it is taken with
   `--no-privileges`), and without it the app connects and gets permission
   errors on every query.
4. **Verify before starting traffic:** `alembic current` matches the expected
   revision, the 12 policies exist, `/readyz` returns 200.
5. **Start one API worker**, watch logs, then the rest.

**Target:** a 14-day retention window with nightly dumps means an RPO of 24
hours and an RTO measured in minutes for a database of this size. State that to
customers accurately — "up to 24 hours of data may be lost" is a very different
promise from "backed up continuously".

**Measured (D-150, timed drill — `scripts/rto_drill.sh`, run2026-12-17 on the
dev sandbox):** 1 000 000 synthetic audit rows → **986 MB** table → **128 MB**
dump: dump 12 s, restore **11 s** (≈ **11.6 MB/s** of dump), verify <1 s,
total rehearsal 23 s. Linear in dump size on that machine: **10 GB ≈ 15 min,
50 GB ≈ 74 min**. **On the deploy host** (the machine running
`docker-compose.prod.yml`, drilled 2026-12-18 with the API stopped): 985 MB
→ 128 MB dump, dump 9 s, restore **10 s** (12.8 MB/s), total rehearsal
**19 s** → **10 GB ≈ 13.4 min, 50 GB ≈ 66.8 min**. Both machines now have
their own number; §7's last drill note is closed.

## 6. Files / object storage

Uploads are not implemented in this codebase yet (`SECURITY_REVIEW.md` §4). When
they are, the storage bucket needs its own lifecycle policy plus a documented
restore path — a database backup does not contain them, and that asymmetry has
surprised people during incidents.

## 7. What is still missing

- ~~**No automated restore verification in CI.**~~ **Closed by D-146:**
  `.github/workflows/restore-rehearsal.yml` runs the rehearsal nightly
  (03:17 UTC), on demand, and whenever `scripts/**` changes. It migrates a
  fresh database, then runs the script inside `postgres:18` — the runner's
  bundled `pg_dump` is 16 and refuses to dump from an 18 server, which is the
  kind of detail that turns a "simple cron" into a workflow that has never
  actually passed. ~~Not yet a restore of last night's production dump.~~
  **Closed by D-149:** the same script now rehearses the backup job's own
  artifact (`--from-latest` picks the newest `$BACKUP_DIR` dump; `--from-dump`
  takes an explicit file), with a 26-hour freshness gate so a stopped backup
  cron fails the rehearsal instead of passing it, and CI runs **all three**
  script modes — self, artifact, newest-in-dir — on every change.
- ~~**No measured RTO.**~~ **Closed by D-150:** the numbers in §5 now come
  from a timed drill that was run (128 MB dump, restore 11 s, projection
  stated with its machine), every rehearsal prints a `TIMING` line so the
  measurement keeps refreshing itself against real data, and CI smokes
  `rto_drill.sh` so the drill cannot rot. ~~The one thing still to do on the
  production host is to *run it there*~~ **Closed 2026-12-18:** run on the
  deploy host (in-container, `PGUSER=mathtricks` on the local socket — the
  compose deliberately publishes no DB port): dump 9 s, restore 10 s, total
  **19 s**, **10 GB ≈ 13.4 min, 50 GB ≈ 66.8 min** — §5 carries both
  machines' numbers.
- **Offsite copy is unverified here** — this sandbox has no object storage
  credentials, so `rclone` was never exercised. The code path is three lines;
  the `BACKUP_REMOTE` unset warning is what keeps it from being forgotten.
