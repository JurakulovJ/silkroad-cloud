#!/usr/bin/env bash
# Part 4/6: install Docker if missing and deploy proxy -> app -> db.
source "$(dirname "$0")/common.sh"; need_root
PKGS=(acl curl openssl gnupg cryptsetup nmap lynis netcat-openbsd libpwquality-tools)
docker compose version >/dev/null 2>&1 || PKGS+=(docker.io docker-compose-v2)
docker buildx version >/dev/null 2>&1 || PKGS+=(docker-buildx)   # used by "compose build"
apt-get update -qq
apt_install "${PKGS[@]}"
systemctl enable --now docker >/dev/null

mountpoint -q "$MEDIA_MNT" || { echo "Run 02-storage.sh first." >&2; exit 1; }
[[ -f "$REPO/compose/proxy/certs/server.crt" ]] || { echo "Run 03-tls.sh first." >&2; exit 1; }

cd "$REPO/compose"
install -d -m 700 secrets
if [[ ! -f secrets/db_password.txt ]]; then
  ( umask 022; openssl rand -hex 24 > secrets/db_password.txt )
fi
chmod 644 secrets/db_password.txt   # readable inside containers; dir 0700 hides it on the host

# The containers run as unprivileged users (nginx 101, app 10001, postgres 70), so these
# non-secret files must be world-readable inside them, whatever umask the repo was unpacked with.
chmod 755 db/init
chmod 644 proxy/nginx.conf app/app.py db/init/*.sql

"${COMPOSE[@]}" build --pull
"${COMPOSE[@]}" up -d --wait
"${COMPOSE[@]}" ps
log "Stack deployed: https://${PORTAL}"
