#!/usr/bin/env bash
# Restore rehearsal (Phase 18, D-086) — SYSTEM_ARCHITECTURE.md §10 asks for a
# rehearsed restore before production. A backup nobody has restored is a hope.
#
# What this proves, in order:
#   1. pg_dump produces a dump at all (catches a broken cron before launch).
#   2. pg_restore into a *fresh* database succeeds — the failure mode that
#      matters, because restoring over the live DB hides dependency errors.
#   3. Row counts match the source.
#   4. Schema-level controls survive the round trip: RLS policies and the
#      partial indexes are inside the dump, not assumed to be in migrations.
#
# Usage:
#   ./scripts/restore_rehearsal.sh [source_db] [scratch_db]
#       dump the live source, then rehearse that dump (D-086).
#   ./scripts/restore_rehearsal.sh --from-dump FILE [scratch_db]
#   ./scripts/restore_rehearsal.sh --from-latest [scratch_db]
#       rehearse an existing backup artifact instead (D-149) — for
#       --from-latest the newest $BACKUP_DIR/mathtricks-*.dump, i.e. last
#       night's production backup. Row counts cannot be compared in these
#       modes (the source has moved on since the dump was taken); what is
#       proven is that THE artifact restores and carries the schema controls.
# Env:    PGHOST / PGUSER must point at the server (see ENVIRONMENT_SETUP.md).
#         BACKUP_DIR for --from-latest.
#         REHEARSAL_MAX_AGE_HOURS (default 26, 0 disables): artifact modes
#         fail when the dump is older than this — rehearsing a stale dump
#         proves last week's backup, so a backup cron that stopped must fail
#         the rehearsal, not pass it.
set -euo pipefail

# D-150: every run measures itself, so the RTO number arrives with real data
# instead of being estimated from table sizes. One machine-readable line at
# the end (parsed by scripts/rto_drill.sh); the phases are timed because
# "restore took 4 minutes" is only actionable if you know where they went.
now_s() { date +%s; }
T0="$(now_s)"
file_bytes() {
  # GNU stat first, BSD/macOS second — the drill runs on both.
  stat -c %s "$1" 2>/dev/null || stat -f %z "$1" 2>/dev/null || echo 0
}

MODE="self"
ARTIFACT=""
case "${1:-}" in
  --from-dump)
    MODE="artifact"
    ARTIFACT="${2:?--from-dump needs a file path}"
    shift 2
    ;;
  --from-latest)
    MODE="latest"
    shift
    ;;
esac

if [ "$MODE" = "self" ]; then
  SRC="${1:-mathtricks}"
  SCRATCH="${2:-mathtricks_restore_rehearsal}"
  DUMP="$(mktemp -t rehearsal-XXXXXX.dump)"
  cleanup() { rm -f "$DUMP"; }
  trap cleanup EXIT
  echo "==> dumping $SRC"
  pg_dump -Fc -f "$DUMP" "$SRC"
  T_DUMPED="$(now_s)"
  DUMP_BYTES="$(file_bytes "$DUMP")"
else
  SCRATCH="${1:-mathtricks_restore_rehearsal}"
  if [ "$MODE" = "latest" ]; then
    : "${BACKUP_DIR:?--from-latest needs BACKUP_DIR set to the backup directory}"
    # No `| head` here: under `set -o pipefail`, head exiting early can SIGPIPE
    # ls and fail the whole rehearsal on a healthy backup. Capture, then take
    # the first line (newest) in the shell.
    ALL_DUMPS="$(ls -1t "$BACKUP_DIR"/mathtricks-*.dump 2>/dev/null || true)"
    ARTIFACT="${ALL_DUMPS%%$'\n'*}"
    if [ -z "$ARTIFACT" ]; then
      echo "FAIL: no mathtricks-*.dump in $BACKUP_DIR — has backup.sh ever run?" >&2
      exit 1
    fi
  fi
  if [ ! -f "$ARTIFACT" ]; then
    echo "FAIL: dump not found: $ARTIFACT" >&2
    exit 1
  fi
  MAX_AGE_HOURS="${REHEARSAL_MAX_AGE_HOURS:-26}"
  if [ "$MAX_AGE_HOURS" -gt 0 ] && [ -n "$(find "$ARTIFACT" -mmin "+$((MAX_AGE_HOURS * 60))" -print)" ]; then
    echo "FAIL: $ARTIFACT is older than ${MAX_AGE_HOURS}h." >&2
    echo "      Rehearsing it would prove last week's backup, not last night's." >&2
    echo "      If backup.sh stopped running, this failure is the alarm. Set" >&2
    echo "      REHEARSAL_MAX_AGE_HOURS=0 to rehearse an old artifact on purpose." >&2
    exit 1
  fi
  # Capture the TOC instead of piping it to grep: `grep -q` exits at the first
  # match, pg_restore then dies of SIGPIPE, and `pipefail` turns a healthy dump
  # into a flaky failure — observed while testing this mode.
  if ! TOC="$(pg_restore --list "$ARTIFACT")"; then
    echo "FAIL: $ARTIFACT is not a restorable pg_dump archive" >&2
    exit 1
  fi
  case "$TOC" in
    *"TABLE DATA public organizations"*) ;;
    *)
      echo "FAIL: $ARTIFACT has no organizations data — wrong or empty artifact" >&2
      exit 1
      ;;
  esac
  DUMP="$ARTIFACT"
  DUMP_BYTES="$(file_bytes "$ARTIFACT")"
  T_DUMPED="$T0"  # nothing to dump: the artifact already exists
  echo "==> rehearsing existing dump $ARTIFACT"
fi

echo "==> recreating scratch database $SCRATCH"
psql -d postgres -qc "DROP DATABASE IF EXISTS \"$SCRATCH\""
psql -d postgres -qc "CREATE DATABASE \"$SCRATCH\""

echo "==> restoring"
pg_restore --no-owner --no-privileges -d "$SCRATCH" "$DUMP"
T_RESTORED="$(now_s)"

echo "==> verifying"
psql -d "$SCRATCH" -v ON_ERROR_STOP=1 <<'SQL'
DO $$
DECLARE
  policies int;
  partials int;
BEGIN
  SELECT count(*) INTO policies
    FROM pg_policies WHERE policyname = 'tenant_isolation';
  SELECT count(*) INTO partials
    FROM pg_indexes
   WHERE indexname IN ('ix_sync_events_pending',
                       'ix_sessions_user_active',
                       'ix_content_nodes_published');

  IF policies <> 12 THEN
    RAISE EXCEPTION 'expected 12 tenant_isolation policies, found %', policies;
  END IF;
  IF partials <> 3 THEN
    RAISE EXCEPTION 'expected 3 partial indexes, found %', partials;
  END IF;
  RAISE NOTICE 'RLS policies: %, partial indexes: %', policies, partials;
END $$;
SQL

if [ "$MODE" = "self" ]; then
  echo "==> comparing row counts"
  for t in organizations users content_nodes questions attempts; do
    a=$(psql -d "$SRC"     -tAc "select count(*) from $t")
    b=$(psql -d "$SCRATCH" -tAc "select count(*) from $t")
    if [ "$a" != "$b" ]; then
      echo "MISMATCH on $t: source=$a restored=$b" >&2
      exit 1
    fi
    echo "    $t: $a"
  done
else
  echo "==> row counts skipped (artifact mode: the source has moved on since the dump)"
fi

T_VERIFIED="$(now_s)"
echo "==> dropping scratch db"
psql -d postgres -qc "DROP DATABASE \"$SCRATCH\""
echo "OK: restore rehearsal passed ($MODE mode)"
# Machine-readable summary (D-150). dump_s is 0 in artifact modes — the dump
# already exists; what those modes measure is restore + verify.
echo "TIMING mode=$MODE dump_s=$((T_DUMPED - T0)) restore_s=$((T_RESTORED - T_DUMPED)) verify_s=$((T_VERIFIED - T_RESTORED)) total_s=$((T_VERIFIED - T0)) dump_bytes=$DUMP_BYTES"
