# Silk Road Academy – Hands-on Runbook (native Ubuntu laptop, ~50 min)

Every command runs **on your Ubuntu laptop** in a terminal, from the repo folder (`~/silkroad-cloud`).
Each step ends with a **Verify** block. Screenshot the verify output for your evidence.
Never screenshot or print `/root/*.txt`, `/root/.edu-backup.pass`, TOTP secrets or scratch codes.

| Item | Value |
|---|---|
| Static service IP | `10.20.0.10` on dummy interface `edu0` (Wi-Fi untouched) |
| DNS (dnsmasq) | `portal.silkroad-edu.internal`, `db.silkroad-edu.internal` → 10.20.0.10 |
| Portal | `https://portal.silkroad-edu.internal` (Nginx TLS → Python app → PostgreSQL) |
| Media storage | 2 GB loop disk `/var/lib/edu-media.img` → `/srv/edu/media` |
| Encrypted vault | LUKS2 `/var/lib/edu-vault.img` → `/srv/edu-vault` |
| Encrypted backups | `/var/backups/edu-archives/*.tar.gz.gpg` (AES-256) |
| Subnets | public `10.20.0.0/24` (edu0), app `10.20.1.0/24`, data `10.20.2.0/24` (internal) |
| Architecture diagram | `docs/architecture.drawio` (page 1 target cloud, page 2 lab prototype) |

---
> Fastest path: `bash run-all.sh` runs steps 0–8 below automatically, with a verification after each step, and logs everything to `evidence/`.

## 0. Git repository
```bash
cd ~ && unzip -o silkroad-cloud.zip && cd silkroad-cloud
git init -b main
git config user.name "Your Name"; git config user.email "you@example.com"
git add .gitignore README.md RUNBOOK.md scripts/common.sh scripts/00-preflight.sh
git commit -m "Add project skeleton, runbook and baseline evidence script"
sudo scripts/00-preflight.sh
```
**Verify:** `git log --oneline` (1 commit) and `ls evidence/` (preflight file present).

## 1. Static IP + local DNS (Part 4)
```bash
sudo scripts/01-network-dns.sh
git add scripts/01-network-dns.sh && git commit -m "Add static service IP (edu0) and dnsmasq local DNS"
```
**Verify:**
```bash
ip -4 -brief addr show edu0                         # edu0 UP 10.20.0.10/24
dig @10.20.0.10 portal.silkroad-edu.internal +short # 10.20.0.10 (direct to dnsmasq)
dig portal.silkroad-edu.internal +short             # 10.20.0.10 (via systemd-resolved)
getent hosts db.silkroad-edu.internal               # 10.20.0.10 db.silkroad-edu.internal
resolvectl query portal.silkroad-edu.internal
dig example.com +short | head -2                    # internet DNS still works
ping -c1 -W2 1.1.1.1                                # Wi-Fi still works
```

## 2. Dedicated media storage (Part 4)
```bash
sudo scripts/02-storage.sh
git add scripts/02-storage.sh && git commit -m "Add loop-backed media storage with RBAC ACLs"
```
**Verify:**
```bash
findmnt /srv/edu/media                              # loop device, ext4, nodev,nosuid,noexec
df -h /srv/edu/media && getfacl -p /srv/edu/media
sudo -u edustudent touch /srv/edu/media/x           # expect: Permission denied (read-only for students)
sudo -u edustaff touch /srv/edu/media/staff-test && ls -l /srv/edu/media   # group edu_staff inherited
```

## 3. TLS certificate (Part 5)
```bash
sudo scripts/03-tls.sh
git add scripts/03-tls.sh && git commit -m "Add lab CA and TLS certificate issuance"
```
**Verify:** `sudo openssl x509 -in /etc/edu-pki/server.crt -noout -subject -issuer -ext subjectAltName`

## 4. Web app + database stack (Part 4/6)
```bash
sudo scripts/04-deploy.sh        # first run downloads images (~150 MB)
git add scripts/04-deploy.sh compose/ && git commit -m "Add Docker Compose stack: TLS proxy, Python portal, PostgreSQL"
```
**Verify – HTTP, HTTPS, TLS:**
```bash
sudo docker compose -f compose/docker-compose.yml ps          # 3 services, healthy
curl -sI http://portal.silkroad-edu.internal | head -3        # 301 -> https
curl -vk https://portal.silkroad-edu.internal 2>&1 | grep -E 'SSL connection|subject:|issuer:|HTTP/'
curl -s https://portal.silkroad-edu.internal | grep -E '<h1>|courses loaded'   # verified via trusted CA
openssl s_client -connect portal.silkroad-edu.internal:443 -servername portal.silkroad-edu.internal </dev/null 2>/dev/null | grep -E 'Protocol|Cipher|Verify return'
openssl s_client -connect portal.silkroad-edu.internal:443 -tls1_1 -cipher DEFAULT:@SECLEVEL=0 </dev/null 2>&1 | tail -2   # expect failure (TLS1.1 off)
curl -sI https://portal.silkroad-edu.internal | grep -Ei 'strict-transport|x-frame|content-security|^server'
```
**Verify – database connectivity and isolation:**
```bash
curl -s https://portal.silkroad-edu.internal/health          # {"status": "ok", "db": "ok", "courses": 4, ...}
sudo docker compose -f compose/docker-compose.yml exec db psql -U academy_app -d academy -c 'SELECT code,title FROM courses;'
nc -zv -w2 db.silkroad-edu.internal 5432                     # expect: refused (DB not exposed)
sudo ss -ltnp | grep -E ':5432|:80 |:443 '                   # 80/443 published (laptop + Wi-Fi), no 5432
sudo docker network inspect silkroad_backend --format 'internal={{.Internal}}'   # internal=true
sudo docker network inspect silkroad_frontend silkroad_backend --format '{{.Name}} {{range .IPAM.Config}}{{.Subnet}}{{end}}'   # 10.20.1.0/24, 10.20.2.0/24
```
**Verify – rate limiting (flood protection):** 100 parallel requests, most get 429 instead of reaching the app:
```bash
seq 100 | xargs -P 50 -I{} curl -s -o /dev/null -w '%{http_code}\n' https://portal.silkroad-edu.internal/ | sort | uniq -c
```

**Verify – portal accounts and roles (Part 5 IAM / RBAC):** open `https://portal.silkroad-edu.internal`
(phones on the same Wi-Fi: `https://<laptop LAN IP>`, accept the certificate warning).
```bash
sudo cat compose/secrets/admin_password.txt      # first admin password: never screenshot it
```
| Try this | Expected |
|---|---|
| Sign up `student1`, password `short` | Refused: 12+ characters, 3 character classes |
| Sign up `student1` with a strong password | Logged in as **student**; can upload, download and delete own files |
| Sign up `tutor1` as staff | Still a **student** until admin approves on the Admin page |
| Admin approves `tutor1`, tutor uploads a brief | Every user can download it; only tutor or admin can delete it |
| Tutor tries to delete a student's file | Refused, and logged as `delete_denied` in the audit log |
| Admin: "Upload on behalf of a user" → `student1` | File appears in student1's list, counts against their quota |
| Five wrong passwords for `student1` | Account locked 15 min; admin can Unlock |
| Admin disables a user | User is logged out at once and cannot log in |

## 5. Encrypted storage (Part 5)
```bash
sudo scripts/05-vault.sh          # choose a strong passphrase (save it in the team password manager)
git add scripts/05-vault.sh && git commit -m "Add LUKS2 encrypted vault for sensitive records"
```
**Verify:**
```bash
sudo cryptsetup status eduvault | head -5
sudo ls -l /srv/edu-vault/records
sudo scripts/05-vault.sh close && ls /srv/edu-vault        # empty while locked
sudo scripts/05-vault.sh prove                            # 0 plaintext hits in raw image
sudo scripts/05-vault.sh                                  # unlock again
```

## 6. Encrypted backup + monitoring (Part 8)
```bash
sudo scripts/06-backup.sh
sudo scripts/09-install-timers.sh
git add scripts/06-backup.sh scripts/07-restore.sh scripts/08-healthcheck.sh scripts/09-install-timers.sh systemd/
git commit -m "Add encrypted backup/restore, health checks and systemd timers"
```
**Verify:**
```bash
sudo ls -lh /var/backups/edu-archives/
sudo scripts/07-restore.sh list latest | head -15          # proves decryption works
sudo file /var/backups/edu-archives/*.gpg | head -1        # "GPG symmetrically encrypted data (AES256 cipher)"
systemctl list-timers 'edu-*' --no-pager
sudo systemctl start edu-health.service; journalctl -t edu-cloud -n 12 --no-pager   # HEALTH OK lines
```

## 7. Security audit + fixes (Part 7)
```bash
sudo scripts/10-audit.sh before                  # nmap -sV -p- on 127.0.0.1, 10.20.0.10, LAN IP + Lynis (≈5–8 min)
sudo cat evidence/audit-before-*/port-vs-ufw.txt
```
**Teammate laptop on the same Wi-Fi (the true firewall test):** `sudo nmap -sV -p- -T4 <your LAN IP>`. Expect only 22/tcp, because web ports are bound to 10.20.0.10 and UFW default-deny blocks everything else.

Then apply the safe fixes. **Keep your current terminal or SSH session open.**
```bash
sudo scripts/11-hardening-fixes.sh
ssh -i ~/.ssh/<eduadmin_key> eduadmin@10.20.0.10            # NEW session: key + TOTP must still work
sudo scripts/10-audit.sh after
grep hardening_index evidence/audit-*/lynis-summary.txt     # compare before vs after
git add scripts/10-audit.sh scripts/11-hardening-fixes.sh && git commit -m "Add audit script and Lynis-driven hardening fixes"
```

## 8. Simulated failure + recovery test (Part 8)
```bash
# Prepare: known-good state + fresh backup
echo "DR test asset $(date)" | sudo tee /srv/edu/media/dr-test-asset.txt >/dev/null
sudo sha256sum /srv/edu/media/dr-test-asset.txt | tee /tmp/dr-before.sha
sudo scripts/06-backup.sh
BK=$(sudo bash -c 'ls -1t /var/backups/edu-archives/edu-backup-*.gpg | head -1')   # pin the good archive
date +%T                                                           # T0 failure begins
# Failure 1: lost media + corrupted web config
sudo rm -f /srv/edu/media/dr-test-asset.txt
echo "garbage" | sudo tee compose/proxy/nginx.conf >/dev/null
sudo docker compose -f compose/docker-compose.yml restart proxy
curl -s --max-time 5 https://portal.silkroad-edu.internal || echo "PORTAL DOWN"
# Failure 2: destroyed database table
sudo docker compose -f compose/docker-compose.yml exec db psql -U academy_app -d academy -c 'DROP TABLE courses;'
curl -s https://portal.silkroad-edu.internal/health || true        # degraded (once proxy is back)
# ---------------- RECOVERY ----------------
sudo scripts/07-restore.sh files "$BK" srv/edu/media/dr-test-asset.txt
sudo scripts/07-restore.sh files "$BK" "$(pwd | sed 's|^/||')/compose/proxy/nginx.conf"
sudo docker compose -f compose/docker-compose.yml restart proxy
sudo scripts/07-restore.sh db "$BK"
date +%T                                                           # T1 recovered (RTO = T1 - T0)
```
**Verify full restoration:**
```bash
sudo sha256sum -c /tmp/dr-before.sha                               # OK
getfacl -p /srv/edu/media/dr-test-asset.txt                        # ACLs restored
curl -s https://portal.silkroad-edu.internal/health                # "db": "ok", "courses": 4
sudo scripts/08-healthcheck.sh && echo ALL HEALTHY
journalctl -t edu-cloud --since "15 min ago" --no-pager | grep -E 'BACKUP|RESTORE|HEALTH FAIL'
```

## 9. Final Git check (Part 6)
```bash
git status            # clean; secrets/certs/evidence are ignored
git log --oneline     # ~8 logical commits
git check-ignore -v compose/secrets/db_password.txt compose/proxy/certs/server.key
git remote add origin <your-repo-url> && git push -u origin main
```

---
### Troubleshooting
| Symptom | Fix |
|---|---|
| `getent hosts portal...` empty but `dig @10.20.0.10` works | `sudo resolvectl dns edu0 10.20.0.10; sudo resolvectl domain edu0 '~silkroad-edu.internal'` |
| dnsmasq fails to start | `sudo journalctl -u dnsmasq -n 20`; check `ip addr show edu0` is UP, then `sudo systemctl restart dnsmasq` |
| proxy restarting | `sudo docker compose -f compose/docker-compose.yml logs proxy` (usually missing certs: re-run step 3) |
| app unhealthy | `... logs app`; DB still initialising, so wait 20 s and run `... up -d --wait` |
| Port 80/443 already in use on 10.20.0.10 | `sudo ss -ltnp | grep 10.20.0.10` and stop the other service |
