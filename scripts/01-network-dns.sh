#!/usr/bin/env bash
# Part 4: predictable static IP + local DNS, without touching Wi-Fi.
#  - edu0: NetworkManager dummy interface, static 10.20.0.10/24 (survives reboot,
#    independent of the DHCP Wi-Fi address).
#  - dnsmasq listens ONLY on 10.20.0.10:53 (no clash with systemd-resolved on 127.0.0.53)
#    and is authoritative for silkroad-edu.internal.
#  - systemd-resolved routes ONLY *.silkroad-edu.internal to it (~ routing domain),
#    so normal internet DNS keeps using the Wi-Fi DNS.
source "$(dirname "$0")/common.sh"; need_root

# 1) Static service IP
if nmcli -t -f NAME connection show | grep -x edu0 >/dev/null; then
  nmcli connection modify edu0 ipv4.method manual ipv4.addresses "${SVC_IP}/24"
else
  nmcli connection add type dummy ifname edu0 con-name edu0 \
    ipv4.method manual ipv4.addresses "${SVC_IP}/24" ipv6.method disabled \
    connection.autoconnect yes
fi
nmcli connection modify edu0 ipv4.dns "$SVC_IP" ipv4.dns-search "~${DOMAIN}" ipv4.ignore-auto-dns yes
nmcli connection up edu0 >/dev/null

# 2) dnsmasq config BEFORE install, so it never tries to bind port 53 on all interfaces
install -d -m 755 /etc/dnsmasq.d
cat > /etc/dnsmasq.d/silkroad.conf <<EOF
# Silk Road Academy local DNS - authoritative for ${DOMAIN} only
listen-address=${SVC_IP}
bind-interfaces
no-resolv
no-hosts
domain-needed
bogus-priv
local=/${DOMAIN}/
host-record=${PORTAL},${SVC_IP}
host-record=${DBNAME_HOST},${SVC_IP}
log-queries
EOF
apt_install dnsmasq bind9-dnsutils
dnsmasq --test
systemctl enable dnsmasq >/dev/null 2>&1
systemctl restart dnsmasq

# 3) Fallback in case NetworkManager did not push the per-link DNS to resolved
if ! resolvectl domain edu0 2>/dev/null | grep -q "~${DOMAIN}"; then
  resolvectl dns edu0 "$SVC_IP"; resolvectl domain edu0 "~${DOMAIN}"
fi

ip -4 -brief addr show edu0
resolvectl status edu0 --no-pager | grep -E 'DNS Servers|DNS Domain' || true
log "edu0 ${SVC_IP} and DNS for ${DOMAIN} configured"
