#!/usr/bin/env bash
# Part 4: dedicated media storage = 2 GB loop-backed ext4 mounted at /srv/edu/media.
# Mount options nodev,nosuid,noexec: uploaded media can never be executed.
source "$(dirname "$0")/common.sh"; need_root; need_groups
if [[ ! -f "$MEDIA_IMG" ]]; then
  fallocate -l 2G "$MEDIA_IMG"; chmod 600 "$MEDIA_IMG"
  mkfs.ext4 -q -L edu-media "$MEDIA_IMG"
fi
install -d -m 755 "$MEDIA_MNT"
FSTAB_LINE="${MEDIA_IMG} ${MEDIA_MNT} ext4 loop,nodev,nosuid,noexec,nofail 0 2"
if ! grep -qF "$MEDIA_IMG" /etc/fstab; then
  cp /etc/fstab "/etc/fstab.bak.${TS}"
  echo "$FSTAB_LINE" >> /etc/fstab
  systemctl daemon-reload 2>/dev/null || true
fi
mountpoint -q "$MEDIA_MNT" || mount "$MEDIA_MNT"

# Ownership + ACLs (set AFTER mounting, on the filesystem root)
chown root:edu_staff "$MEDIA_MNT"
chmod 2770 "$MEDIA_MNT"                              # setgid: new files inherit edu_staff
setfacl -m g:edu_admins:rwx,g:edu_students:rx,u:${APP_UID}:rx "$MEDIA_MNT"
setfacl -d -m g:edu_staff:rwx,g:edu_admins:rwx,g:edu_students:rx,u:${APP_UID}:rx "$MEDIA_MNT"
rm -rf "${MEDIA_MNT}/lost+found" 2>/dev/null || true

# Sample asset so the portal and backups have something to show
[[ -f "${MEDIA_MNT}/welcome-reel.txt" ]] || \
  echo "Silk Road Academy sample media asset (placeholder)" > "${MEDIA_MNT}/welcome-reel.txt"

findmnt "$MEDIA_MNT"; ls -ld "$MEDIA_MNT"; getfacl -p "$MEDIA_MNT"
log "Media storage mounted at ${MEDIA_MNT}"
