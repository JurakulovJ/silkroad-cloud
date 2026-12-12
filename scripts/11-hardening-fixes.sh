#!/usr/bin/env bash
# Part 7: SAFE fixes for common Lynis findings. Each block is independent and idempotent.
# SSH SAFETY: keep your current SSH/terminal session open; config is validated with
# `sshd -t` and rolled back automatically if invalid. Test a NEW login before closing.
source "$(dirname "$0")/common.sh"; need_root
command -v sshd >/dev/null || { echo "openssh-server is missing: run scripts/01b-identity-access.sh first." >&2; exit 1; }

# 1) Kernel/network sysctls (Lynis KRNL-6000). ip_forward is NOT touched (Docker needs it).
cat > /etc/sysctl.d/60-edu-hardening.conf <<'EOF'
kernel.kptr_restrict = 2
kernel.dmesg_restrict = 1
kernel.sysrq = 0
fs.suid_dumpable = 0
net.ipv4.conf.all.accept_redirects = 0
net.ipv4.conf.default.accept_redirects = 0
net.ipv4.conf.all.send_redirects = 0
net.ipv4.conf.all.accept_source_route = 0
net.ipv4.conf.all.log_martians = 1
net.ipv6.conf.all.accept_redirects = 0
EOF
sysctl --system >/dev/null && log "FIX sysctl hardening applied"

# 2) No core dumps (Lynis KRNL-5820)
echo '* hard core 0' > /etc/security/limits.d/60-edu-nocore.conf && log "FIX core dumps disabled"

# 3) Legal banner (BANN-7126/7130)
BANNER="Authorised use only - Silk Road Academy of Digital Arts. Activity is logged."
echo "$BANNER" > /etc/issue; echo "$BANNER" > /etc/issue.net

# 4) Extra SSH hardening (SSH-7408) - validated before it takes effect
F=/etc/ssh/sshd_config.d/20-edu-lynis.conf
cat > "$F" <<'EOF'
AllowTcpForwarding no
AllowAgentForwarding no
X11Forwarding no
MaxSessions 2
ClientAliveInterval 300
ClientAliveCountMax 2
TCPKeepAlive no
LogLevel VERBOSE
Banner /etc/issue.net
EOF
if sshd -t; then
  systemctl reload ssh 2>/dev/null || true      # socket-activated sshd reads config per connection
  log "FIX SSH drop-in applied (sshd -t passed)"
else
  rm -f "$F"; log "SSH drop-in INVALID - rolled back, nothing changed"
fi

# 5) UFW: rate-limit SSH instead of plain allow (no gap: add LIMIT first, then drop ALLOW)
ufw limit 22/tcp >/dev/null
ufw --force delete allow 22/tcp >/dev/null 2>&1 || true
ufw logging low >/dev/null
log "FIX UFW: 22/tcp rate-limited, logging low"
# Optional (decide as a team): web ports are bound to 10.20.0.10 only, so 80/443 on the
# LAN have no listener. Remove the LAN rules to match reality:
#   sudo ufw delete allow 80/tcp && sudo ufw delete allow 443/tcp

# 6) Audit daemon (ACCT-9628) and default umask 027 (AUTH-9328)
apt_install auditd && systemctl enable --now auditd >/dev/null
sed -i 's/^UMASK\s.*/UMASK\t\t027/' /etc/login.defs
log "FIX auditd enabled, UMASK 027"

sshd -T | grep -Ei '^(allowtcpforwarding|x11forwarding|maxsessions|loglevel|banner) '
ufw status numbered
