#!/usr/bin/env bash
# Parts 4/5: identity and access - groups, users, SSH keys, MFA, password policy, firewall.
# STARTER: section 1 is a worked example. The team writes sections 2-5.
source "$(dirname "$0")/common.sh"; need_root

# 1) RBAC: permissions are given to groups, and users only get rights by membership.
for g in edu_admins edu_staff edu_students; do
  getent group "$g" >/dev/null || groupadd "$g"
done

# add_user NAME GROUP - no password is set, so the account cannot log in with one.
add_user() {
  id "$1" >/dev/null 2>&1 || useradd --create-home --shell /bin/bash "$1"
  usermod --append --groups "$2" "$1"     # --append keeps any other groups
}
add_user eduadmin   edu_admins
add_user edustaff   edu_staff
add_user edustudent edu_students
for u in eduadmin edustaff edustudent; do id "$u"; passwd --status "$u"; done
log "Section 1 done: groups and users"
# TEAM DECISION: does eduadmin get full sudo, or only named commands? (not granted yet)

# 2) TODO SSH: openssh-server, keys only, no root login, AllowGroups edu_admins.
#    Run `sshd -t` before reloading.
# 3) TODO MFA: libpam-google-authenticator, in /etc/pam.d/sshd ONLY (never common-auth,
#    which would also lock the desktop login and sudo).
# 4) TODO Password policy: pwquality.conf (length, complexity), login.defs (ageing).
# 5) TODO Firewall: ufw default deny incoming, allow 22/tcp, then enable.

echo "Sections 2-5 are not written yet." >&2
exit 1    # stops run-all.sh here; delete these two lines when sections 2-5 are finished
