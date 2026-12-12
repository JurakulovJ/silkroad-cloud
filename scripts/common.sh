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
EVID="${REPO}/evidence"
TS="$(date +%Y%m%d-%H%M%S)"

need_root() { [[ ${EUID} -eq 0 ]] || { echo "Run with sudo." >&2; exit 1; }; }
log() { echo "[$(date +%H:%M:%S)] $*"; logger -t edu-cloud -- "$*" || true; }
