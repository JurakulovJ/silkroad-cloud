# Silk Road Academy – Runbook

Run everything on the Ubuntu laptop, from the repo folder, in a terminal.
Shortcut: `bash run-all.sh` runs steps 1–8 and saves a log in `evidence/`.
Never screenshot passwords: `compose/secrets/*`, `/root/.edu-backup.pass`, TOTP codes.

| What | Where |
|---|---|
| Portal | `https://portal.silkroad-edu.internal` (Nginx → Python app → PostgreSQL) |
| Service IP + DNS | `10.20.0.10` on `edu0`, dnsmasq for `silkroad-edu.internal` |
| Subnets | edu0 `10.20.0.0/24`, app `10.20.1.0/24`, database `10.20.2.0/24` (internal) |
| Media / vault / backups | `/srv/edu/media`, `/srv/edu-vault` (LUKS2), `/var/backups/edu-archives` (GPG) |
| Diagram | `docs/architecture.pdf` (page 1 cloud design, page 2 this laptop) |

## 1. Network and DNS
```bash
sudo scripts/01-network-dns.sh
ip -4 -brief addr show edu0                    # 10.20.0.10/24
dig portal.silkroad-edu.internal +short        # 10.20.0.10
```

## 2. Media storage
```bash
sudo scripts/02-storage.sh
findmnt /srv/edu/media                         # ext4, nodev,nosuid,noexec
sudo -u edustudent touch /srv/edu/media/x      # Permission denied
```

## 3. TLS certificate
```bash
sudo scripts/03-tls.sh
```

## 4. Portal and database
```bash
sudo scripts/04-deploy.sh
curl -s https://portal.silkroad-edu.internal/health          # "db": "ok"
curl -sI http://portal.silkroad-edu.internal | head -1       # 301 to https
nc -zv -w2 db.silkroad-edu.internal 5432                     # refused: database is not exposed
seq 100 | xargs -P 50 -I{} curl -s -o /dev/null -w '%{http_code}\n' https://portal.silkroad-edu.internal/ | sort | uniq -c   # many 429 = rate limit works
```
Admin password: `sudo cat compose/secrets/admin_password.txt` (user `admin`).

| Try | Expected |
|---|---|
| Sign up with a short password | Refused (12+ characters, 3 character types) |
| Sign up as student | Can upload, download and delete own files |
| Sign up as staff | Stays student until admin approves |
| Staff deletes a student's file | Refused and written to the audit log |
| Admin uploads for a student | File belongs to the student |
| 5 wrong passwords | Account locked 15 min, admin can unlock |

**Phones and other laptops:** put them on the same network and open `https://<laptop IP>`
(accept the certificate warning). Laptop IP: `ip -4 route get 1.1.1.1 | grep -oP 'src \K\S+'`

**Finding – campus Wi-Fi.** On the campus Wi-Fi (UDEA) the phone could not reach the laptop at
all: a test page on the laptop got no request from the phone. The access point blocks traffic
between devices (client isolation). That is a security control, so we did not try to get around
it. Fix: connect the laptop to the phone's hotspot. Tested 13 Dec 2026 with a Xiaomi 14 hotspot:
the portal opened on the phone. In the cloud design (diagram page 1) users come in through the
internet gateway and load balancer, so this problem does not happen there.

## 5. Encrypted vault
```bash
sudo scripts/05-vault.sh                       # choose a strong passphrase and save it
sudo scripts/05-vault.sh close && ls /srv/edu-vault   # empty while locked
sudo scripts/05-vault.sh prove                 # no plain text in the raw image
sudo scripts/05-vault.sh                       # unlock again
```

## 6. Backups and monitoring
```bash
sudo scripts/06-backup.sh
sudo scripts/09-install-timers.sh              # hourly backup, health check every 5 min
sudo scripts/07-restore.sh list latest | head  # backup decrypts
journalctl -t edu-cloud -n 12 --no-pager       # HEALTH OK lines
```

## 7. Security audit
```bash
sudo scripts/10-audit.sh before                # nmap + Lynis, 5–8 min
sudo scripts/11-hardening-fixes.sh             # keep your current session open
sudo scripts/10-audit.sh after
grep hardening_index evidence/audit-*/lynis-summary.txt   # before vs after
```
From a teammate's laptop on the phone hotspot: `sudo nmap -sV -p- -T4 <laptop IP>`.
Expect 22, 80 and 443. Docker opens 80/443 itself and skips UFW (audit finding).

## 8. Failure and recovery test
```bash
echo "DR test $(date)" | sudo tee /srv/edu/media/dr-test.txt >/dev/null
sudo sha256sum /srv/edu/media/dr-test.txt > /tmp/dr.sha
sudo scripts/06-backup.sh
BK=$(sudo bash -c 'ls -1t /var/backups/edu-archives/edu-backup-*.gpg | head -1')
date +%T                                                           # T0: break things
sudo rm /srv/edu/media/dr-test.txt
sudo docker compose -f compose/docker-compose.yml exec db psql -U academy_app -d academy -c 'DROP TABLE courses;'
sudo scripts/07-restore.sh files "$BK" srv/edu/media/dr-test.txt   # recover
sudo scripts/07-restore.sh db "$BK"
date +%T                                                           # T1: RTO = T1 - T0
sudo sha256sum -c /tmp/dr.sha && sudo scripts/08-healthcheck.sh
```

## Problems
| Problem | Fix |
|---|---|
| Portal name not found | `sudo systemctl restart dnsmasq`, check `ip addr show edu0` is UP |
| Proxy keeps restarting | Certificates missing: run step 3 again |
| App unhealthy | Database still starting: wait 20 s |
| Phone cannot open the portal | Campus Wi-Fi blocks it: use the phone hotspot and the laptop's new IP |
