#!/usr/bin/env bash
# Part 8 monitoring. Run by edu-health.timer every 5 min; read with:
#   journalctl -t edu-cloud --since "1 hour ago"
source "$(dirname "$0")/common.sh"
FAIL=0
check() { if bash -c "$2" >/dev/null 2>&1; then log "HEALTH OK   $1"; else log "HEALTH FAIL $1"; FAIL=1; fi; }
check "dns ${PORTAL}"        "dig +short ${PORTAL} | grep -qx ${SVC_IP}"
check "https portal"         "curl -sf --max-time 5 https://${PORTAL}/ -o /dev/null"
check "app->db /health"      "curl -sf --max-time 5 https://${PORTAL}/health | grep -q '\"db\": \"ok\"'"
check "containers healthy"   "[ \$(${COMPOSE[*]} ps --status running -q | wc -l) -ge 3 ]"
check "db port not on host"  "! ss -ltn | grep -q ':5432 '"
check "ufw active"           "ufw status | grep -q 'Status: active'"
check "media mounted"        "mountpoint -q ${MEDIA_MNT}"
check "media disk < 90%"     "[ \$(df --output=pcent ${MEDIA_MNT} | tail -1 | tr -dc 0-9) -lt 90 ]"
check "backup < ${BACKUP_MAX_AGE_MIN}min old"    "find ${BACKUP_DIR} -name 'edu-backup-*.gpg' -mmin -${BACKUP_MAX_AGE_MIN} | grep -q ."
exit $FAIL
