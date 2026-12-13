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
# First admin account for the portal: a random password, created once. Read it with
#   sudo cat compose/secrets/admin_password.txt     (never commit, print or screenshot it)
if [[ ! -f secrets/admin_password.txt ]]; then
  ( umask 022; echo "Adm-$(openssl rand -hex 8)-Sr9" > secrets/admin_password.txt )
fi
chmod 644 secrets/admin_password.txt

# Upload folder: written only by the portal's service account (uid 10001); host admins can
# read it for backup checks; host students and staff cannot browse other people's files.
UP="$MEDIA_MNT/uploads"
install -d "$UP"
setfacl -b "$UP"
chown "$APP_UID:edu_admins" "$UP"; chmod 2750 "$UP"

# The containers run as unprivileged users (nginx 101, app 10001, postgres 70), so these
# non-secret files must be world-readable inside them, whatever umask the repo was unpacked with.
chmod 755 db/init
chmod 644 proxy/nginx.conf db/init/*.sql
find app -type d -exec chmod 755 {} +; find app -type f -exec chmod 644 {} +

# Networks whose subnets changed must be recreated: stop the stack first (data volume is kept).
for net in frontend:10.20.1.0/24 backend:10.20.2.0/24; do
  have=$(docker network inspect "silkroad_${net%%:*}" --format '{{range .IPAM.Config}}{{.Subnet}}{{end}}' 2>/dev/null || true)
  if [[ -n "$have" && "$have" != "${net#*:}" ]]; then "${COMPOSE[@]}" down; break; fi
done

"${COMPOSE[@]}" build --pull
"${COMPOSE[@]}" up -d --wait
"${COMPOSE[@]}" ps
log "Stack deployed: https://${PORTAL}"
LANIP=$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="src"){print $(i+1);exit}}')
echo
echo "Portal on this laptop:      https://${PORTAL}"
[[ -n "$LANIP" ]] && echo "From phones on this Wi-Fi:  https://${LANIP}   (accept the certificate warning)"
echo "Admin login: user 'admin', password: sudo cat ${REPO}/compose/secrets/admin_password.txt"
