"""features/manage_courses: admin adds and deletes courses."""
import re

from entities import audit, course
from shared.db import UniqueViolation
from shared.lib import esc


def courses_card(courses, csrf):
    csrf = f"<input type='hidden' name='csrf' value='{esc(csrf)}'>"
    out = ["<div class='card'><h2>Courses</h2><table><tr><th>Code</th><th>Title</th><th></th></tr>"]
    for cid, code, title in courses:
        out.append(f"<tr><td>{esc(code)}</td><td>{esc(title)}</td><td><form method='post' action='/admin/courses' "
                   f"data-confirm='Delete course {esc(code)}?'>{csrf}<input type='hidden' name='action' value='delete'>"
                   f"<input type='hidden' name='id' value='{cid}'><button class='danger'>Delete</button></form></td></tr>")
    out.append(f"</table><form method='post' action='/admin/courses'>{csrf}<input type='hidden' name='action' value='add'>"
               "<label>New course</label><input name='code' placeholder='AN310' required maxlength='12'> "
               "<input name='title' placeholder='Title' required maxlength='120'> <button>Add</button></form></div>")
    return "".join(out)


def handle(req, conn, current, f):
    ip, action = req.client_ip(), f.get("action", "")
    if action == "add":
        code, title = f.get("code", "").strip().upper()[:12], f.get("title", "").strip()[:120]
        if not re.fullmatch(r"[A-Z0-9]{2,12}", code) or not title:
            return req.redirect("/admin?err=Course+code:+2-12+letters+or+digits,+and+a+title.")
        try:
            course.add(conn, code, title)
        except UniqueViolation:
            return req.redirect("/admin?err=That+course+code+exists.")
        audit.record(conn, current["username"], ip, "add_course", f"{code} {title}")
        return req.redirect("/admin?ok=Course+added.")
    if action == "delete":
        code = course.delete(conn, int(f.get("id", 0)))
        if code:
            audit.record(conn, current["username"], ip, "delete_course", code)
        return req.redirect("/admin?ok=Course+deleted.")
    req.redirect("/admin")
