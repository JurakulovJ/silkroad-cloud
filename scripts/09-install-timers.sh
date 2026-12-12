#!/usr/bin/env bash
# Part 8: systemd timers - hourly encrypted backup (RPO 1 h, catches up if laptop was off)
# and a health check every 5 minutes.
# Cron alternative (if you prefer cron; do not use both):
#   echo "0 * * * * root $REPO/scripts/06-backup.sh" | sudo tee /etc/cron.d/edu-backup
source "$(dirname "$0")/common.sh"; need_root
for u in "$REPO"/systemd/*; do
  sed "s|@REPO@|$REPO|g" "$u" > "/etc/systemd/system/$(basename "$u")"
done
systemctl daemon-reload
systemctl enable --now edu-backup.timer edu-health.timer
systemctl list-timers 'edu-*' --no-pager
