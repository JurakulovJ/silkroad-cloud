#!/usr/bin/env bash
# Part 7: Lynis full audit + Nmap full-port service scans, then compare with UFW.
# Usage: sudo scripts/10-audit.sh [label]     e.g. "before" / "after"
# NOTE: scanning your own IPs travels over the loopback path, which UFW always allows.
# Self-scans show what is LISTENING; to test the FIREWALL, scan from a teammate's laptop:
#   sudo nmap -sV -p- -T4 <your-LAN-IP>
source "$(dirname "$0")/common.sh"; need_root
LABEL="${1:-run}"; D="$EVID/audit-$LABEL-$TS"; mkdir -p "$D"; cd "$D"
LANIP=$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="src"){print $(i+1);exit}}')

declare -A TARGETS=([loopback]=127.0.0.1 [service]="$SVC_IP")
[[ -n "$LANIP" ]] && TARGETS[lan]="$LANIP"
for name in "${!TARGETS[@]}"; do
  log "nmap -sV -p- ${TARGETS[$name]} ($name)"
  nmap -sV -p- -T4 -oN "nmap-$name.txt" -oG "nmap-$name.gnmap" "${TARGETS[$name]}" >/dev/null
done
nmap -p 443 --script ssl-enum-ciphers,ssl-cert -oN nmap-tls.txt "$SVC_IP" >/dev/null

ss -tulpn > listening-sockets.txt
ufw status verbose > ufw-status.txt
UFW_PORTS=$(ufw status | awk '/ALLOW|LIMIT/ {print $1}' | grep -oE '^[0-9]+' | sort -un | tr '\n' ' ')
{
  echo "UFW allows (tcp): ${UFW_PORTS}"
  printf '%-10s %-16s %-6s %-24s %s\n' TARGET IP PORT SERVICE "IN-UFW?"
  for name in "${!TARGETS[@]}"; do
    grep -oE '[0-9]+/open/tcp//[^/]*' "nmap-$name.gnmap" | while IFS=/ read -r port _ _ _ svc; do
      if [[ " $UFW_PORTS " == *" $port "* ]]; then inufw=yes; else inufw="NO (blocked from LAN by default-deny)"; fi
      printf '%-10s %-16s %-6s %-24s %s\n' "$name" "${TARGETS[$name]}" "$port" "$svc" "$inufw"
    done
  done
} | tee port-vs-ufw.txt

log "Lynis full audit (3-6 min)"
lynis audit system --no-colors > lynis.txt 2>&1 || true
cp /var/log/lynis-report.dat . 2>/dev/null || true
{ grep -E '^hardening_index=' lynis-report.dat
  echo "--- warnings";    grep -E '^warning\[\]=' lynis-report.dat | cut -d= -f2-
  echo "--- suggestions"; grep -E '^suggestion\[\]=' lynis-report.dat | cut -d= -f2- | head -40
} > lynis-summary.txt || true
head -25 lynis-summary.txt
log "Audit evidence in $D"
