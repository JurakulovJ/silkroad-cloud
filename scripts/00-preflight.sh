#!/usr/bin/env bash
# Read-only snapshot of the existing baseline (no secrets printed).
source "$(dirname "$0")/common.sh"; need_root
set +e +o pipefail   # diagnostics only: one failing check must not stop the snapshot
mkdir -p "$EVID"; OUT="$EVID/preflight-$TS.txt"
{
  echo "== Host ==";    hostnamectl; uname -r
  echo "== Network =="; ip -4 -brief addr; ip route; resolvectl status --no-pager 2>/dev/null | head -40 || true
  echo "== UFW ==";     ufw status verbose
  echo "== Listening sockets =="; ss -tulpn
  echo "== SSH effective config =="
  sshd -T | grep -Ei '^(permitrootlogin|pubkeyauthentication|passwordauthentication|kbdinteractiveauthentication|authenticationmethods|maxauthtries|logingracetime|usepam) '
  echo "== RBAC =="; getent group edu_admins edu_staff edu_students
  for u in eduadmin edustaff edustudent javohir; do id "$u" || true; done
  echo "== /srv/edu =="; ls -ld /srv/edu /srv/edu/*; getfacl -p /srv/edu/* 2>/dev/null
  echo "== Password policy =="; grep -Ev '^\s*(#|$)' /etc/security/pwquality.conf
  grep -E '^PASS_(MAX|MIN|WARN)' /etc/login.defs
  echo "== Docker =="; docker --version 2>/dev/null || echo "docker not installed"
} 2>&1 | tee "$OUT"
log "Preflight saved to $OUT"
