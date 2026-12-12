#!/usr/bin/env bash
# Part 8: timestamped, encrypted, verified backup.
# Contents: /srv/edu (incl. media, ACLs), system configs, compose project, PostgreSQL dump.
# Pipeline: tar --acls --xattrs | gpg AES-256 -> .tar.gz.gpg + .sha256, then test-decrypt.
# Archives are encrypted themselves, so automation works even while the LUKS vault is locked.
source "$(dirname "$0")/common.sh"; need_root
install -d -m 700 "$BACKUP_DIR"
if [[ ! -f "$BACKUP_PASSFILE" ]]; then
  ( umask 077; openssl rand -base64 32 > "$BACKUP_PASSFILE" )
  echo "Created $BACKUP_PASSFILE - store an OFFLINE copy; without it backups cannot be decrypted."
fi
STAGE="$(mktemp -d /run/edu-backup.XXXX)"; chmod 700 "$STAGE"
trap 'rm -rf "$STAGE"' EXIT

# Consistent logical DB dump (custom tables, --clean so restore replaces objects)
if "${COMPOSE[@]}" ps --status running --services 2>/dev/null | grep -x db >/dev/null; then
  "${COMPOSE[@]}" exec -T db sh -c 'pg_dump --clean --if-exists -U "$POSTGRES_USER" "$POSTGRES_DB"' > "$STAGE/academy.sql"
else
  log "WARNING: db container not running - backup has no DB dump"; : > "$STAGE/academy.sql"
fi

REL_REPO="${REPO#/}"
CANDIDATES=(srv/edu etc/ssh/sshd_config.d etc/sudoers.d etc/security/pwquality.conf
  etc/login.defs etc/pam.d/sshd etc/ufw etc/dnsmasq.d etc/edu-pki etc/fstab
  etc/NetworkManager/system-connections/edu0.nmconnection "$REL_REPO/compose")
# Newer Ubuntu keeps NetworkManager profiles in netplan. Add only edu0's file: the others
# hold personal Wi-Fi passwords.
EDU0_UUID=$(nmcli -g connection.uuid connection show edu0 2>/dev/null || true)
if [[ -n "$EDU0_UUID" ]]; then CANDIDATES+=("etc/netplan/90-NM-$EDU0_UUID.yaml"); fi
# Vault: while unlocked, its records go into the (encrypted) archive. While locked, keep
# a copy of the LUKS image itself, refreshed only when the image has changed.
if mountpoint -q "$VAULT_MNT"; then
  CANDIDATES+=("${VAULT_MNT#/}/records")
elif [[ -f "$VAULT_IMG" && ! -e "/dev/mapper/$VAULT_NAME" && "$VAULT_IMG" -nt "$BACKUP_DIR/edu-vault.img" ]]; then
  cp "$VAULT_IMG" "$BACKUP_DIR/edu-vault.img.tmp"
  mv "$BACKUP_DIR/edu-vault.img.tmp" "$BACKUP_DIR/edu-vault.img"
  log "Locked vault image copied to $BACKUP_DIR"
fi
SRC=(); for p in "${CANDIDATES[@]}"; do if [[ -e "/$p" ]]; then SRC+=("$p"); fi; done

OUT="$BACKUP_DIR/edu-backup-$TS.tar.gz.gpg"; START=$(date +%s)
tar --acls --xattrs --exclude='lost+found' -cpzf - -C / "${SRC[@]}" -C "$STAGE" academy.sql \
 | gpg --batch --yes --pinentry-mode loopback --passphrase-file "$BACKUP_PASSFILE" \
       --symmetric --cipher-algo AES256 -o "$OUT"
( cd "$BACKUP_DIR" && sha256sum "$(basename "$OUT")" > "$(basename "$OUT").sha256" )

# Verify: checksum + full decrypt + list
( cd "$BACKUP_DIR" && sha256sum -c --quiet "$(basename "$OUT").sha256" )
COUNT=$(gpg --batch -q --pinentry-mode loopback --passphrase-file "$BACKUP_PASSFILE" -d "$OUT" | tar -tzf - | wc -l)

prune_backups "$BACKUP_DIR"

# Second copy on another disk, so one disk failure cannot destroy data and backups together
if [[ -n "$BACKUP_COPY_DIR" && -d "$BACKUP_COPY_DIR" ]]; then
  cp "$OUT" "$OUT.sha256" "$BACKUP_COPY_DIR/"
  if [[ -f "$BACKUP_DIR/edu-vault.img" ]]; then cp -u "$BACKUP_DIR/edu-vault.img" "$BACKUP_COPY_DIR/"; fi
  prune_backups "$BACKUP_COPY_DIR"
  log "Second copy written to $BACKUP_COPY_DIR"
else
  log "WARNING: no second copy (BACKUP_COPY_DIR unset or not mounted) - backup is on the same disk as the data"
fi
log "BACKUP OK $(basename "$OUT") size=$(du -h "$OUT" | cut -f1) entries=$COUNT verified=yes secs=$(( $(date +%s)-START ))"
