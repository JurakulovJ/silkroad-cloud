#!/usr/bin/env bash
# Part 8: restore from an encrypted backup. Checksum is verified first every time.
#   sudo scripts/07-restore.sh list  [latest|FILE]          list archive contents
#   sudo scripts/07-restore.sh files [latest|FILE] PATH     restore one path in place (e.g. srv/edu/media)
#   sudo scripts/07-restore.sh db    [latest|FILE]          restore PostgreSQL from academy.sql
#   sudo scripts/07-restore.sh stage [latest|FILE]          full extract to /tmp for inspection
source "$(dirname "$0")/common.sh"; need_root
MODE="${1:?mode: list|files|db|stage}"; FILE="${2:-latest}"; MEMBER="${3:-}"
if [[ "$FILE" == latest ]]; then FILE=$(ls -1t "$BACKUP_DIR"/edu-backup-*.gpg | head -1 || true); fi
[[ -f "$FILE" ]] || { echo "No backup found in $BACKUP_DIR" >&2; exit 1; }
( cd "$(dirname "$FILE")" && sha256sum -c "$(basename "$FILE").sha256" )
dec() { gpg --batch -q --pinentry-mode loopback --passphrase-file "$BACKUP_PASSFILE" -d "$FILE"; }
START=$(date +%s)
case "$MODE" in
  list)  dec | tar -tvzf - ;;
  files) [[ -n "$MEMBER" ]] || { echo "Give a path inside the archive, e.g. srv/edu/media" >&2; exit 1; }
         if [[ "$MEMBER" == "${VAULT_MNT#/}"* ]] && ! mountpoint -q "$VAULT_MNT"; then
           echo "Unlock the vault first (05-vault.sh), or records would land unencrypted on disk." >&2; exit 1
         fi
         dec | tar --acls --xattrs -xpzf - -C / "$MEMBER" ;;
  db)    BYTES=$(dec | tar -xzOf - academy.sql | wc -c)
         (( BYTES > 0 )) || { echo "This backup has no database dump; choose an older one." >&2; exit 1; }
         dec | tar -xzOf - academy.sql | "${COMPOSE[@]}" exec -T db sh -c 'psql -q -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
         "${COMPOSE[@]}" restart app ;;   # on start the app adds columns an older dump lacks
  stage) T="/tmp/edu-restore-$TS"; install -d -m 700 "$T"; dec | tar --acls --xattrs -xpzf - -C "$T"; echo "Extracted to $T" ;;
  *) echo "Unknown mode" >&2; exit 1 ;;
esac
log "RESTORE OK mode=$MODE from $(basename "$FILE") ${MEMBER} in $(( $(date +%s)-START ))s"
