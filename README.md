# silkroad-cloud

Infrastructure-as-code for the **Silk Road Academy of Digital Arts** lab platform (UDE6035CM).
It runs natively on an Ubuntu laptop. Follow `RUNBOOK.md`; every script is idempotent and runs with `sudo` from the repo root.

| Script | Part | Purpose |
|---|---|---|
| `00-preflight.sh` | 4/5 | Read-only baseline evidence |
| `01-network-dns.sh` | 4 | Static IP 10.20.0.10 (dummy `edu0`), dnsmasq for `silkroad-edu.internal` |
| `01b-identity-access.sh` | 4/5 | **To be written by the team**: groups, users, SSH keys, MFA, password policy, UFW |
| `02-storage.sh` | 4 | 2 GB loop-backed ext4 at `/srv/edu/media`, setgid + ACLs |
| `03-tls.sh` | 5 | Lab CA + ECDSA certificate for `portal.silkroad-edu.internal` |
| `04-deploy.sh` + `compose/` | 4/5/6 | Nginx (non-root, TLS, rate limits) → Python portal (login, sign-up, student/staff/admin roles, uploads, admin panel, audit log) → PostgreSQL (internal network) |
| `compose/app/src/` | 4 | Portal code in Feature-Sliced Design layers: `app` (startup, routing) → `pages` → `widgets` → `features` (auth, upload/download/delete file, manage users/courses) → `entities` (user, session, file, course, audit) → `shared` (config, DB pool, security, HTTP, CSS/JS). Each layer imports only from layers below it. |
| `05-vault.sh` | 5 | LUKS2 encrypted vault for sensitive records |
| `06-backup.sh` / `07-restore.sh` | 8 | GPG AES-256 archives (files, configs, DB dump), verified restore |
| `08-healthcheck.sh`, `09-install-timers.sh`, `systemd/` | 8 | 5-min health checks, hourly backup timer (RPO 1 h) |
| `docs/architecture.drawio` (+ `.pdf`, `.png`) | 3 | Architecture: page 1 target public-cloud design, page 2 the lab prototype with a component mapping |
| `10-audit.sh` / `11-hardening-fixes.sh` | 7 | Nmap `-sV -p-` + Lynis, port-vs-UFW comparison, safe fixes |

**Using it from phones:** the campus Wi-Fi blocks traffic between devices (client isolation), so connect the laptop to a phone hotspot and open `https://<laptop IP>` on any device on that hotspot. See RUNBOOK step 4.

Secrets (DB password, TLS keys, backup passphrase) are generated locally and git-ignored.

AI acknowledgement: drafted with AI assistance (Claude, Anthropic) under the module's Amber policy. The team ran, tested and adapted every script, and all evidence comes from real runs.
