"""features/manage_users: admin approves staff, changes roles, disables, unlocks and deletes accounts."""
from urllib.parse import quote

from entities import audit, file, session, user
from shared.config import ROLES
from shared.lib import esc, human, remove_upload


def _hidden(csrf):
    return f"<input type='hidden' name='csrf' value='{esc(csrf)}'>"


def pending_table(pending, csrf):
    csrf = _hidden(csrf)
    out = ["<div class='card'><h2>Staff requests waiting for approval</h2><table><tr><th>User</th><th>Signed up</th><th></th></tr>"]
    for uid, name, *_rest in pending:
        out.append(f"<tr><td>{esc(name)}</td><td>{esc(_rest[4])}</td><td>"
                   f"<form method='post' action='/admin/users/{uid}'>{csrf}<input type='hidden' name='action' value='approve'><button>Approve as staff</button></form> "
                   f"<form method='post' action='/admin/users/{uid}'>{csrf}<input type='hidden' name='action' value='reject'><button class='light'>Keep as student</button></form></td></tr>")
    out.append("</table></div>")
    return "".join(out)


def users_table(users, current):
    csrf = _hidden(current["csrf"])
    out = ["<div class='card'><h2>Users</h2><table><tr><th>User</th><th>Role</th><th>Status</th><th>Files</th><th>Change role</th><th></th></tr>"]
    for uid, name, role, req, disabled, locked, created, nfiles, size in users:
        status = "disabled" if disabled else ("locked (failed logins)" if locked else "active")
        if uid == current["id"]:
            tools, role_form = "<span class='muted'>you</span>", ""
        else:
            opts = "".join(f"<option{' selected' if r == role else ''}>{r}</option>" for r in ROLES)
            role_form = (f"<form method='post' action='/admin/users/{uid}'>{csrf}<input type='hidden' name='action' value='role'>"
                         f"<select name='role'>{opts}</select> <button class='light'>Set</button></form>")
            toggle = "enable" if disabled else "disable"
            tools = (f"<form method='post' action='/admin/users/{uid}'>{csrf}<input type='hidden' name='action' value='{toggle}'>"
                     f"<button class='light'>{toggle.capitalize()}</button></form> "
                     f"<form method='post' action='/admin/users/{uid}' data-confirm='Delete {esc(name)} and all their files?'>{csrf}"
                     f"<input type='hidden' name='action' value='delete'><button class='danger'>Delete</button></form>")
            if locked:
                tools = (f"<form method='post' action='/admin/users/{uid}'>{csrf}<input type='hidden' name='action' value='unlock'>"
                         f"<button class='light'>Unlock</button></form> ") + tools
        out.append(f"<tr><td>{esc(name)}</td><td><span class='tag {esc(role)}'>{esc(role)}</span></td><td>{status}</td>"
                   f"<td>{nfiles} ({human(size)})</td><td>{role_form}</td><td>{tools}</td></tr>")
    out.append("</table></div>")
    return "".join(out)


def handle(req, conn, current, uid, f):
    ip, action = req.client_ip(), f.get("action", "")
    target = user.get(conn, uid)
    if not target:
        return req.redirect("/admin?err=No+such+user.")
    if uid == current["id"]:
        return req.redirect("/admin?err=You+cannot+change+your+own+account+here.")
    name, actor = target[0], current["username"]
    if action == "approve":
        user.approve_staff(conn, uid)
        audit.record(conn, actor, ip, "approve_staff", name)
        return req.redirect("/admin?ok=" + quote(f"{name} is now staff."))
    if action == "reject":
        user.reject_staff(conn, uid)
        audit.record(conn, actor, ip, "reject_staff", name)
        return req.redirect("/admin?ok=" + quote(f"{name} stays a student."))
    if action == "role" and f.get("role") in ROLES:
        user.set_role(conn, uid, f["role"])
        session.end_all_for(conn, uid)            # new rights apply at next login
        audit.record(conn, actor, ip, "set_role", f"{name}: {target[1]} -> {f['role']}")
        return req.redirect("/admin?ok=" + quote(f"{name} is now {f['role']}."))
    if action in ("disable", "enable"):
        user.set_disabled(conn, uid, action == "disable")
        if action == "disable":
            session.end_all_for(conn, uid)
        audit.record(conn, actor, ip, action, name)
        return req.redirect("/admin?ok=" + quote(f"{name} {action}d."))
    if action == "unlock":
        user.clear_lock(conn, uid)
        audit.record(conn, actor, ip, "unlock", name)
        return req.redirect("/admin?ok=" + quote(f"{name} unlocked."))
    if action == "delete":
        stored = file.stored_names_of(conn, uid)
        user.delete(conn, uid)
        for s in stored:
            remove_upload(s)
        audit.record(conn, actor, ip, "delete_user", f"{name} and {len(stored)} files")
        return req.redirect("/admin?ok=" + quote(f"Deleted {name} and {len(stored)} files."))
    req.redirect("/admin")
