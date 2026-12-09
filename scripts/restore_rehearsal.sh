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
# Usage:  ./scripts/restore_rehearsal.sh [source_db] [scratch_db]
# Env:    PGHOST / PGUSER must point at the server (see ENVIRONMENT_SETUP.md).
set -euo pipefail

SRC="${1:-mathtricks}"
SCRATCH="${2:-mathtricks_restore_rehearsal}"
DUMP="$(mktemp -t rehearsal-XXXXXX.dump)"

cleanup() { rm -f "$DUMP"; }
trap cleanup EXIT

echo "==> dumping $SRC"
pg_dump -Fc -f "$DUMP" "$SRC"

echo "==> recreating scratch database $SCRATCH"
psql -d postgres -qc "DROP DATABASE IF EXISTS \"$SCRATCH\""
psql -d postgres -qc "CREATE DATABASE \"$SCRATCH\""

echo "==> restoring"
pg_restore --no-owner --no-privileges -d "$SCRATCH" "$DUMP"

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

echo "==> dropping scratch db"
psql -d postgres -qc "DROP DATABASE \"$SCRATCH\""
echo "OK: restore rehearsal passed"
