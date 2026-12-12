# Shared settings. Sourced by every script; run scripts with sudo from the repo root.
# All scripts run on the native Ubuntu laptop (no VM).
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DOMAIN="silkroad-edu.internal"
SVC_IP="10.20.0.10"                       # static service IP on dummy interface edu0
PORTAL="portal.${DOMAIN}"
DBNAME_HOST="db.${DOMAIN}"
MEDIA_IMG="/var/lib/edu-media.img"        # 2 GB loop-backed ext4 for media
MEDIA_MNT="/srv/edu/media"
APP_UID=10001                             # portal container service account
VAULT_IMG="/var/lib/edu-vault.img"        # 512 MB LUKS2 container
VAULT_NAME="eduvault"
VAULT_MNT="/srv/edu-vault"
BACKUP_DIR="/var/backups/edu-archives"    # GPG-encrypted archives (root 0700)
BACKUP_PASSFILE="/root/.edu-backup.pass"  # root 0600 - never commit, print or screenshot
COMPOSE=(docker compose -f "${REPO}/compose/docker-compose.yml")
BACKUP_MAX_AGE_MIN=90                     # alert threshold: hourly backup (RPO 1 h) + margin
# Optional second copy on another disk. Set BACKUP_COPY_DIR=/path in this file:
BACKUP_COPY_DIR=""
if [[ -r /etc/default/edu-backup ]]; then source /etc/default/edu-backup; fi
EVID="${REPO}/evidence"
TS="$(date +%Y%m%d-%H%M%S)"

need_root() { [[ ${EUID} -eq 0 ]] || { echo "Run with sudo." >&2; exit 1; }; }
# apt without a controlling terminal. Under sudo's pty, apt-get was suspended (state T)
# after installing, which froze the whole run. setsid removes the terminal it stopped on.
apt_install() {
  DEBIAN_FRONTEND=noninteractive setsid --wait \
    apt-get install -y -qq -o Dpkg::Use-Pty=0 "$@" </dev/null >/dev/null
}
need_groups() {
  local g
  for g in edu_admins edu_staff edu_students; do
    getent group "$g" >/dev/null || { echo "Group $g is missing: run scripts/01b-identity-access.sh first." >&2; exit 1; }
  done
}
# Retention: newest 24 archives, then the newest one per day, up to 7 days in total.
prune_backups() {
  local f d n=0; local -A days=()
  while read -r f; do
    n=$((n+1)); d="${f##*edu-backup-}"; d="${d:0:8}"
    if (( n <= 24 )); then days[$d]=1; continue; fi
    if [[ -z "${days[$d]:-}" ]] && (( ${#days[@]} < 7 )); then days[$d]=1; continue; fi
    rm -f -- "$f" "$f.sha256"
  done < <(ls -1r "$1"/edu-backup-*.gpg)
}
log() { echo "[$(date +%H:%M:%S)] $*"; logger -t edu-cloud -- "$*" || true; }
