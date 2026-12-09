#!/usr/bin/env bash
# Nightly database backup (Phase 19, D-091) — SYSTEM_ARCHITECTURE.md §10:
# "Backups: nightly pg_dump + offsite copy".
#
# The rehearsal script (D-086) proves a dump can be restored. This is the thing
# that produces the dumps. They are different jobs and it matters that they are:
# a backup schedule nobody restores is unverified, and a restore script with no
# schedule never runs.
#
# Design notes:
#   * Custom format (-Fc), not plain SQL: compressed and restorable table by
#     table with pg_restore.
#   * Timestamped filename, and never overwrite: the most common backup bug is
#     a cron that rotates onto the file it is still writing.
#   * Retention by count, not by date arithmetic. `find -mtime +7` deletes
#     things you did not expect when the clock or the run frequency changes.
#   * Offsite copy via `rclone` if configured. A backup on the same disk as the
#     database is not a backup; it is a second copy of the same failure.
#   * It verifies the dump is readable (pg_restore --list) before declaring
#     success. A truncated dump exits 0 far more often than anyone expects.
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/var/backups/mathtricks}"
RETENTION="${BACKUP_RETENTION:-14}"
SRC="${PGDATABASE:-mathtricks}"

mkdir -p "$BACKUP_DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT="$BACKUP_DIR/mathtricks-$STAMP.dump"

echo "==> dumping $SRC -> $OUT"
# Write to a partial name and rename only on success. pg_dump creates its
# output file before connecting, so a failed dump otherwise leaves an empty
# .dump behind — and an empty file matching the rotation glob is how "we have
# 14 days of backups" turns out to be 14 empty files. Found by running this
# script against a database that does not exist.
PARTIAL="$OUT.partial"
trap 'rm -f "$PARTIAL"' EXIT
pg_dump -Fc --no-owner --no-privileges -f "$PARTIAL" "$SRC"

echo "==> verifying the dump is readable"
if ! pg_restore --list "$PARTIAL" > /dev/null; then
    echo "FATAL: dump is not readable; refusing to keep it or rotate" >&2
    exit 1
fi
mv "$PARTIAL" "$OUT"

SIZE="$(stat -c %s "$OUT" 2>/dev/null || stat -f %z "$OUT")"
echo "==> dump size: ${SIZE} bytes"
# A dump far smaller than the last one is the signature of a partial write or a
# database that silently lost its data.
LATEST_PREV="$(ls -1t "$BACKUP_DIR"/mathtricks-*.dump 2>/dev/null | sed -n 2p || true)"
if [ -n "$LATEST_PREV" ]; then
    PREV_SIZE="$(stat -c %s "$LATEST_PREV" 2>/dev/null || stat -f %z "$LATEST_PREV")"
    if [ "$PREV_SIZE" -gt 0 ] && [ "$SIZE" -lt $((PREV_SIZE / 2)) ]; then
        echo "WARNING: new dump is less than half the previous one ($SIZE vs $PREV_SIZE)." >&2
        echo "WARNING: check before relying on it." >&2
    fi
fi

if [ -n "${BACKUP_REMOTE:-}" ]; then
    echo "==> copying offsite to $BACKUP_REMOTE"
    rclone copy "$OUT" "$BACKUP_REMOTE"
else
    echo "==> BACKUP_REMOTE unset: backup is LOCAL ONLY (same disk as the DB)"
fi

echo "==> rotating to the newest $RETENTION dumps"
# shellcheck disable=SC2012 # filenames are generated, never user-supplied
ls -1t "$BACKUP_DIR"/mathtricks-*.dump | tail -n +$((RETENTION + 1)) | while read -r old; do
    echo "    removing $old"
    rm -f "$old"
done

echo "OK: $OUT"
