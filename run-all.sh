#!/usr/bin/env bash
# One-command demo: runs RUNBOOK steps 0-8 on this laptop with a verification after each.
# Usage (as your normal user, NOT with sudo):   bash run-all.sh
#   AUTO=1 bash run-all.sh   -> no "press Enter" pauses
# Everything printed is also saved to evidence/run-all-<time>.log (your real evidence).
set -uo pipefail
cd "$(dirname "$(readlink -f "$0")")"
REPO="$PWD"; DC=(sudo docker compose -f compose/docker-compose.yml)
URL="https://portal.silkroad-edu.internal"
chmod +x scripts/*.sh
mkdir -p evidence; LOG="evidence/run-all-$(date +%Y%m%d-%H%M%S).log"
exec > >(tee -a "$LOG") 2>&1

step()  { echo; echo "================================================================"; echo "  $*"; echo "================================================================"; }
v()     { echo; echo "\$ $*"; bash -c "$*"; }                       # verification (never aborts)
run()   { echo; echo "\$ $*"; "$@" || { echo "!!! FAILED: $* (see RUNBOOK troubleshooting). Stopping."; exit 1; }; }
pause() { [[ "${AUTO:-0}" == 1 ]] || read -rp $'\n--- Press Enter for the next step (Ctrl+C to stop) --- ' _ </dev/tty; }
commit(){ local m="$1"; shift; git add "$@" >/dev/null 2>&1; if git commit -qm "$m" >/dev/null 2>&1; then echo "git: committed \"$m\""; else echo "git: nothing new to commit"; fi; }

echo "Silk Road Academy lab - full run on $(hostname) at $(date)"
echo "You will be asked for your sudo password once (and a LUKS passphrase in step 5)."
sudo -v || exit 1
( while true; do sudo -n true; sleep 50; kill -0 "$$" 2>/dev/null || exit; done ) 2>/dev/null &
KEEP=$!; trap 'kill $KEEP 2>/dev/null' EXIT

step "STEP 0 - Git repository + baseline evidence"
if [[ ! -d .git ]]; then git init -q -b main; fi
git config user.name  >/dev/null || git config user.name  "$(whoami)"
git config user.email >/dev/null || git config user.email "$(whoami)@$(hostname)"
commit "Add project skeleton, runbook and baseline evidence script" .gitignore README.md RUNBOOK.md run-all.sh scripts/common.sh scripts/00-preflight.sh
if sudo scripts/00-preflight.sh >/dev/null 2>&1; then echo "baseline saved in evidence/"; else echo "baseline saved (some checks reported errors - see evidence/preflight-*.txt)"; fi
pause

step "STEP 1 - Static IP 10.20.0.10 (edu0) + local DNS (dnsmasq)"
run sudo scripts/01-network-dns.sh
v "ip -4 -brief addr show edu0"
v "dig @10.20.0.10 portal.silkroad-edu.internal +short"
v "dig portal.silkroad-edu.internal +short"
v "getent hosts db.silkroad-edu.internal"
v "dig example.com +short | head -2   # internet DNS still works"
commit "Add static service IP (edu0) and dnsmasq local DNS" scripts/01-network-dns.sh
pause

step "STEP 1b - Users, RBAC groups, SSH keys, MFA, password policy, firewall"
[[ -f scripts/01b-identity-access.sh ]] || { echo "!!! scripts/01b-identity-access.sh is not written yet. Stopping."; exit 1; }
run sudo scripts/01b-identity-access.sh
v "getent group edu_admins edu_staff edu_students"
v "sudo ufw status verbose"
commit "Add users, RBAC groups, SSH keys, MFA, password policy and firewall" scripts/01b-identity-access.sh
pause

step "STEP 2 - Dedicated media storage (loop disk -> /srv/edu/media)"
run sudo scripts/02-storage.sh
v "findmnt /srv/edu/media; df -h /srv/edu/media | tail -1"
v "sudo -u edustudent touch /srv/edu/media/x 2>&1 || true   # expect Permission denied"
v "sudo -u edustaff touch /srv/edu/media/staff-test && ls -l /srv/edu/media"
commit "Add loop-backed media storage with RBAC ACLs" scripts/02-storage.sh
pause

step "STEP 3 - TLS certificate (lab CA)"
run sudo scripts/03-tls.sh
commit "Add lab CA and TLS certificate issuance" scripts/03-tls.sh
pause

step "STEP 4 - Web app + database (Docker Compose) - first run downloads ~150 MB"
run sudo scripts/04-deploy.sh
v "${DC[*]} ps"
v "curl -sI http://portal.silkroad-edu.internal | head -3   # expect 301"
v "curl -sv $URL 2>&1 | grep -E 'SSL connection|subject:|issuer:|verify ok|< HTTP/'"
v "curl -s $URL | grep -oE '<p>[^<]*</p>|<li>[^<]*</li>'"
v "curl -s $URL/health; echo"
v "curl -sI $URL | grep -Ei 'strict-transport|x-frame|content-security|^server'"
v "openssl s_client -connect portal.silkroad-edu.internal:443 -tls1_1 -cipher DEFAULT:@SECLEVEL=0 </dev/null 2>&1 | grep -E 'Cipher is|alert' | head -1   # TLS1.1 refused"
v "${DC[*]} exec -T db psql -U academy_app -d academy -c 'SELECT code,title FROM courses;'"
v "nc -zv -w2 db.silkroad-edu.internal 5432 2>&1 | tail -1   # expect refused: DB not exposed"
v "sudo ss -ltnp | grep -E ':5432|:80 |:443 ' || true"
commit "Add Docker Compose stack: TLS proxy, Python portal, PostgreSQL" scripts/04-deploy.sh compose/
pause

step "STEP 5 - Encrypted vault (LUKS2) - choose a strong passphrase and save it"
run sudo scripts/05-vault.sh
v "sudo scripts/05-vault.sh close && sudo ls -A /srv/edu-vault; echo '(empty while locked)'"
v "sudo scripts/05-vault.sh prove"
run sudo scripts/05-vault.sh
commit "Add LUKS2 encrypted vault for sensitive records" scripts/05-vault.sh
pause

step "STEP 6 - Encrypted backup + monitoring timers"
run sudo scripts/06-backup.sh
v "sudo ls -lh /var/backups/edu-archives/"
v "sudo file /var/backups/edu-archives/*.gpg | head -1"
v "sudo scripts/07-restore.sh list latest | head -12"
run sudo scripts/09-install-timers.sh
v "sudo systemctl start edu-health.service; journalctl -t edu-cloud -n 10 --no-pager"
commit "Add encrypted backup/restore, health checks and systemd timers" scripts/06-backup.sh scripts/07-restore.sh scripts/08-healthcheck.sh scripts/09-install-timers.sh systemd/
pause

step "STEP 7 - Security audit (Lynis full + nmap -sV -p-) - about 5-8 minutes"
run sudo scripts/10-audit.sh before
v "cat evidence/audit-before-*/port-vs-ufw.txt"
commit "Add audit script" scripts/10-audit.sh
read -rp $'\nApply the safe hardening fixes now (SSH drop-in validated by sshd -t, UFW limit 22)? [y/N] ' A </dev/tty
if [[ "${A,,}" == y ]]; then
  run sudo scripts/11-hardening-fixes.sh
  echo ">>> In ANOTHER terminal, test a NEW login now: ssh -i ~/.ssh/<eduadmin_key> eduadmin@10.20.0.10"
  pause
  run sudo scripts/10-audit.sh after
  v "grep -h hardening_index evidence/audit-*/lynis-summary.txt"
  commit "Add Lynis-driven hardening fixes" scripts/11-hardening-fixes.sh
fi
pause

step "STEP 8 - Simulated failure + recovery test"
echo "DR test asset $(date)" | sudo tee /srv/edu/media/dr-test-asset.txt >/dev/null
sudo sha256sum /srv/edu/media/dr-test-asset.txt | tee /tmp/dr-before.sha
cp compose/proxy/nginx.conf /tmp/nginx.conf.orig
run sudo scripts/06-backup.sh
# Pin this known-good archive: the hourly timer could otherwise make a damaged one "latest"
BK=$(sudo bash -c 'ls -1t /var/backups/edu-archives/edu-backup-*.gpg | head -1')
T0=$(date +%s); echo; echo ">>> T0 $(date +%T) - injecting failures"
sudo rm -f /srv/edu/media/dr-test-asset.txt
echo "garbage" | sudo tee compose/proxy/nginx.conf >/dev/null
"${DC[@]}" restart proxy >/dev/null 2>&1; sleep 3
v "curl -s --max-time 5 $URL >/dev/null && echo 'portal still up?!' || echo 'PORTAL DOWN (expected)'"
v "${DC[*]} exec -T db psql -U academy_app -d academy -c 'DROP TABLE courses;'"
echo; echo ">>> RECOVERY"
run sudo scripts/07-restore.sh files "$BK" srv/edu/media/dr-test-asset.txt
run sudo scripts/07-restore.sh files "$BK" "${REPO#/}/compose/proxy/nginx.conf"
"${DC[@]}" restart proxy >/dev/null; sleep 3
run sudo scripts/07-restore.sh db "$BK"
T1=$(date +%s); echo ">>> T1 $(date +%T) - measured RTO: $((T1-T0)) seconds"
v "sudo sha256sum -c /tmp/dr-before.sha"
v "diff /tmp/nginx.conf.orig compose/proxy/nginx.conf && echo 'nginx.conf restored identical'"
v "curl -s $URL/health; echo"
v "sudo scripts/08-healthcheck.sh && echo ALL HEALTHY"

step "DONE"
v "git log --oneline"
v "git status --short"
echo; echo "Full log saved to: $REPO/$LOG"
