#!/usr/bin/env bash
# Part 5: encrypted storage for sensitive files - 512 MB LUKS2 container.
# Usage: sudo scripts/05-vault.sh [open|close|prove]
#   open  (default) create on first run, unlock and mount at /srv/edu-vault
#   close unmount and lock
#   prove show that the raw container holds no readable plaintext
# Choose a strong passphrase when asked; keep it in the team password manager only.
source "$(dirname "$0")/common.sh"; need_root
ACTION="${1:-open}"
case "$ACTION" in
close)
  if mountpoint -q "$VAULT_MNT"; then umount "$VAULT_MNT"; fi
  if [[ -e /dev/mapper/$VAULT_NAME ]]; then cryptsetup close "$VAULT_NAME"; fi
  log "Vault locked"; exit 0 ;;
prove)
  echo "Plaintext hits for 'STUDENT-RECORD' in raw container (expect 0):"
  grep -a -c "STUDENT-RECORD" "$VAULT_IMG" || true
  cryptsetup luksDump "$VAULT_IMG" | grep -E '^(Version|\s+cipher|\s+PBKDF)' | head -5 || true
  exit 0 ;;
esac
need_groups
# First run: build in a temporary file and rename it only once it is formatted, so a
# mistyped passphrase leaves nothing behind and the script can simply be run again.
if [[ ! -f "$VAULT_IMG" ]]; then
  NEWIMG="$VAULT_IMG.new"
  cleanup() { cryptsetup close "$VAULT_NAME" 2>/dev/null || true; rm -f "$NEWIMG"; }
  trap cleanup EXIT
  rm -f "$NEWIMG"; fallocate -l 512M "$NEWIMG"; chmod 600 "$NEWIMG"
  cryptsetup luksFormat --type luks2 --batch-mode --verify-passphrase "$NEWIMG"
  cryptsetup open "$NEWIMG" "$VAULT_NAME"
  mkfs.ext4 -q -L eduvault "/dev/mapper/$VAULT_NAME"
  mv "$NEWIMG" "$VAULT_IMG"
  trap - EXIT
fi
if [[ ! -e /dev/mapper/$VAULT_NAME ]]; then cryptsetup open "$VAULT_IMG" "$VAULT_NAME"; fi
install -d -m 700 "$VAULT_MNT"
mountpoint -q "$VAULT_MNT" || mount -o nodev,nosuid,noexec "/dev/mapper/$VAULT_NAME" "$VAULT_MNT"
chown root:edu_admins "$VAULT_MNT"; chmod 2770 "$VAULT_MNT"
install -d -m 2770 -o root -g edu_admins "$VAULT_MNT/records"
F="$VAULT_MNT/records/student-records-sample.csv"
if [[ ! -f "$F" ]]; then
  printf 'id,name,course,marker\n1,Test Student A,AN210,STUDENT-RECORD\n2,Test Student B,VF305,STUDENT-RECORD\n' > "$F"
  chgrp edu_admins "$F"; chmod 660 "$F"
fi
cryptsetup status "$VAULT_NAME" | grep -E 'type|cipher|keysize'
ls -l "$VAULT_MNT/records"
log "Vault unlocked at $VAULT_MNT"
