"""pages/admin: statistics, staff approvals, users, upload-on-behalf, courses, database and audit log."""
from entities import audit, course, user as users_entity
from features.manage_courses import courses_card
from features.manage_users import pending_table, users_table
from features.upload_file import upload_button, upload_dialog
from shared.lib import esc, human, upload_disk


def _db_stats(conn):
    return conn.execute(
        "SELECT (SELECT count(*) FROM users), (SELECT count(*) FROM files), (SELECT COALESCE(sum(size),0) FROM files), "
        "(SELECT count(*) FROM courses), (SELECT count(*) FROM sessions WHERE expires_at > now()), "
        "pg_size_pretty(pg_database_size(current_database())), version()").fetchone()


def render(req, conn, user):
    users = users_entity.list_with_usage(conn)
    pending = [u for u in users if u[3] == "staff"]
    stats = _db_stats(conn)
    parts = ["<h1>Administration</h1>"]
    if pending:
        parts.append(pending_table(pending, user["csrf"]))
    parts.append(users_table(users, user))
    owners = "".join(f"<option value='{u[0]}'>{esc(u[1])} ({esc(u[2])})</option>" for u in users if not u[4])
    parts.append("<div class='card'><h2>Upload on behalf of a user</h2>"
                 + "<p>The file belongs to the user you choose and counts against their quota.</p>" + upload_button("Choose file and user")
                 + upload_dialog(user, course.list_titles(conn), owners)
                 + "<p class='muted'>All files, with delete buttons, are on the <a href='/files'>Files</a> page.</p></div>")
    parts.append("<div class='grid'>" + courses_card(course.list_all(conn), user["csrf"]))
    try:
        du = upload_disk()
        disk = f"{human(du.used)} used of {human(du.total)}"
    except OSError:
        disk = "unavailable"
    parts.append(f"<div class='card'><h2>Database and storage</h2><table>"
                 f"<tr><td>Users</td><td>{stats[0]}</td></tr><tr><td>Files</td><td>{stats[1]} ({human(stats[2])})</td></tr>"
                 f"<tr><td>Courses</td><td>{stats[3]}</td></tr><tr><td>Active sessions</td><td>{stats[4]}</td></tr>"
                 f"<tr><td>Database size</td><td>{esc(stats[5])}</td></tr><tr><td>Media disk</td><td>{esc(disk)}</td></tr>"
                 f"<tr><td>Server</td><td class='muted'>{esc(stats[6].split(' on ')[0])}</td></tr></table></div></div>")
    parts.append("<div class='card'><h2>Audit log (latest 60)</h2><table><tr><th>Time</th><th>User</th><th>IP</th><th>Action</th><th>Detail</th></tr>")
    parts += [f"<tr><td>{esc(a)}</td><td>{esc(b)}</td><td>{esc(c)}</td><td>{esc(d)}</td><td>{esc(e)}</td></tr>"
              for a, b, c, d, e in audit.latest(conn, 60)]
    parts.append("</table></div>")
    req.page(user, "Admin", "".join(parts), flash=req.flash_from_query())
