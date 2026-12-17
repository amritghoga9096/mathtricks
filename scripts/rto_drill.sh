#!/usr/bin/env bash
# Timed RTO drill (D-150) — BACKUP_AND_RECOVERY.md §5/§7.
#
# §5 promised "an RTO measured in minutes for a database of this size" and §7
# called out that no such measurement existed: the numbers were read off table
# sizes, not taken with a stopwatch. This is the stopwatch.
#
# What it does:
#   1. Clones the source database (TEMPLATE copy — exact production schema,
#      zero alembic coupling). Fails with a clear message when a live
#      connection blocks the clone: a drill is a planned exercise, so stop
#      the API or point SOURCE_DB at an idle database.
#   2. Fills `audit_logs` — no foreign keys, append-only, and the table that
#      actually grows in production — with $ROWS synthetic rows of
#      near-random content (compressible padding would flatter the numbers).
#   3. Runs the normal rehearsal against the drill database and parses its
#      TIMING line: dump / restore / verify, and the dump's byte size.
#   4. Prints a report with throughput and a linear projection, then drops
#      the drill database (left behind on failure, for inspection).
#
# Usage:  ./scripts/rto_drill.sh [rows]     # default 1000000 (~600 MB)
# Env:    PGHOST / PGUSER as for restore_rehearsal.sh;
#         SOURCE_DB (default mathtricks), DRILL_DB, SCRATCH_DB.
set -euo pipefail

ROWS="${1:-1000000}"
SOURCE_DB="${SOURCE_DB:-mathtricks}"
DRILL_DB="${DRILL_DB:-mathtricks_rto_drill}"
SCRATCH_DB="${SCRATCH_DB:-mathtricks_rto_scratch}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

case "$ROWS" in
  ''|*[!0-9]*)
    echo "FAIL: rows must be a number, got: $ROWS" >&2
    exit 1
    ;;
esac

now_s() { date +%s; }

echo "==> cloning $SOURCE_DB -> $DRILL_DB"
psql -d postgres -qc "DROP DATABASE IF EXISTS \"$DRILL_DB\" WITH (FORCE)" >/dev/null 2>&1 || \
  psql -d postgres -qc "DROP DATABASE IF EXISTS \"$DRILL_DB\""
if ! psql -d postgres -qc "CREATE DATABASE \"$DRILL_DB\" TEMPLATE \"$SOURCE_DB\""; then
  echo "FAIL: could not clone $SOURCE_DB. A live connection to the template" >&2
  echo "      blocks CREATE DATABASE ... TEMPLATE — stop the API (this is a" >&2
  echo "      planned drill) or set SOURCE_DB to an idle database." >&2
  exit 1
fi

echo "==> filling audit_logs with $ROWS synthetic rows"
FILL_T0="$(now_s)"
psql -d "$DRILL_DB" -v ON_ERROR_STOP=1 -qc "
  INSERT INTO audit_logs
    (id, actor_user_id, actor_ip, action, entity_type, entity_id,
     before, after, request_id, created_at)
  SELECT
    gen_random_uuid(), gen_random_uuid(), '10.0.' || (g % 256) || '.7',
    'rto_drill.event', 'attempt', g::text,
    jsonb_build_object('k', md5(g::text), 'p', repeat(md5(g::text || 'a'), 8)),
    jsonb_build_object('k', md5(g::text || 'b'), 'p', repeat(md5(g::text || 'b'), 8)),
    'drill-' || g::text,
    now() - (g * interval '1 second')
  FROM generate_series(1, $ROWS) AS g;"
FILL_S=$(( $(now_s) - FILL_T0 ))
TABLE_BYTES="$(psql -d "$DRILL_DB" -tAc "select pg_total_relation_size('audit_logs')")"

echo "==> rehearsing the drill database (self mode)"
set +e
OUT="$(bash "$SCRIPT_DIR/restore_rehearsal.sh" "$DRILL_DB" "$SCRATCH_DB" 2>&1)"
RC=$?
set -e
printf '%s\n' "$OUT"
if [ "$RC" -ne 0 ]; then
  echo "FAIL: rehearsal failed (rc=$RC); drill database $DRILL_DB left for inspection" >&2
  exit "$RC"
fi

TIMING="$(printf '%s\n' "$OUT" | sed -n 's/^TIMING //p' | tail -n 1)"
if [ -z "$TIMING" ]; then
  echo "FAIL: rehearsal printed no TIMING line — has restore_rehearsal.sh changed?" >&2
  exit 1
fi
field() { sed -n "s/.*$1=\([0-9]*\).*/\1/p" <<<"$TIMING"; }
DUMP_S="$(field dump_s)"
RESTORE_S="$(field restore_s)"
VERIFY_S="$(field verify_s)"
TOTAL_S="$(field total_s)"
DUMP_BYTES="$(field dump_bytes)"

# Guard the division: a sub-second restore on a tiny drill rounds to 0.
[ "$RESTORE_S" -gt 0 ] || RESTORE_S=1
[ "$DUMP_S" -gt 0 ] || DUMP_S=1

psql -d postgres -qc "DROP DATABASE IF EXISTS \"$DRILL_DB\" WITH (FORCE)" >/dev/null 2>&1 || \
  psql -d postgres -qc "DROP DATABASE IF EXISTS \"$DRILL_DB\"" >/dev/null

echo
echo "==================== RTO DRILL REPORT (D-150) ===================="
echo "rows filled:            $ROWS  (${FILL_S}s)"
echo "audit_logs size:        $(awk -v b="$TABLE_BYTES" 'BEGIN{printf "%.1f MB", b/1048576}')"
echo "dump size:              $(awk -v b="$DUMP_BYTES" 'BEGIN{printf "%.1f MB", b/1048576}')"
echo "dump:                   ${DUMP_S}s  ($(awk -v b="$DUMP_BYTES" -v t="$DUMP_S" 'BEGIN{printf "%.1f", b/1048576/t}') MB/s)"
echo "restore:                ${RESTORE_S}s  ($(awk -v b="$DUMP_BYTES" -v t="$RESTORE_S" 'BEGIN{printf "%.1f", b/1048576/t}') MB/s)"
echo "verify (RLS + counts):  ${VERIFY_S}s"
echo "total rehearsal:        ${TOTAL_S}s"
echo "-------------------------------------------------------------------"
echo "projection (linear in dump size, measured on THIS machine):"
awk -v b="$DUMP_BYTES" -v t="$RESTORE_S" 'BEGIN{
  per_gb = t / (b/1073741824);
  printf "  1 GB dump  ~ %.0f s restore\n", per_gb;
  printf " 10 GB dump  ~ %.1f min restore\n", per_gb*10/60;
  printf " 50 GB dump  ~ %.1f min restore\n", per_gb*50/60;
}'
echo "==================================================================="
