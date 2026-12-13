"""pages/home: welcome text and course list for visitors; a dashboard after log in."""
from urllib.parse import quote

from entities import course, file
from features.upload_file import upload_button, upload_dialog
from shared.config import QUOTA
from shared.lib import esc, human, media_count
from shared.ui import SCENE, STRIP
from widgets import file_table


def render(req, conn, user):
    courses = course.list_titles(conn)
    body = _dashboard(conn, user, courses) if user else _welcome(courses)
    req.page(user, "Home", body, flash=req.flash_from_query())


def _welcome(courses):
    items = "".join(f"<li><b>{esc(c)}</b> - {esc(t)}</li>" for c, t in courses)
    return ("<h1>Silk Road Academy of Digital Arts</h1>"
            "<p>Log in to share project files with your tutors, or sign up as a student or staff member.</p>"
            "<div class='card'><h2>Courses</h2>"
            f"<p>{len(courses)} courses loaded from PostgreSQL | media assets: {media_count()}</p><ul>{items}</ul></div>{SCENE}")


def _tile(number, label, href):
    return f"<a class='card tile' href='{href}'><b>{number}</b><span>{label}</span></a>"


def _recent(title, files, href, empty):
    items = "".join(f"<li><a class='file' href='/files/{f['id']}'>{file_table.badge(f)}<span>{esc(f['title'])}"
                    f"<small>{esc(f['kind'])} | {esc(f['course'] or 'General')} | {esc(f['owner'])} | {esc(f['at'])}</small></span></a></li>"
                    for f in files[:5])
    return (f"<div class='card'><div class='top'><h2>{title}</h2><a href='{href}'>See all</a></div>"
            + (f"<ul>{items}</ul>" if items else f"<p class='empty'>{empty}</p>") + "</div>")


def _dashboard(conn, user, courses):
    files = file.list_visible(conn, user)
    materials = [f for f in files if f["owner_role"] == "staff"]
    mine = [f for f in files if f["owner_id"] == user["id"]]
    work = [f for f in files if f["owner_role"] == "student" and f["owner_id"] != user["id"]]
    used, quota = sum(f["size"] for f in mine), QUOTA[user["role"]]
    storage = (f"<b>{human(used)}</b><span>used of {human(quota)}</span><progress max='{quota}' value='{used}'></progress>"
               if quota else f"<b>{human(used)}</b><span>used (no limit)</span>")
    pending = ("<p class='msg wait'>Your staff request is waiting for an administrator. Until then you have a student account.</p>"
               if user["requested_role"] == "staff" else "")
    second = (_recent("Your latest files", mine, "/files?tab=mine", "You have not uploaded anything yet.")
              if user["role"] == "student" else
              _recent("Latest student work", work, "/files?tab=work", "No student has handed in work yet."))
    cards = "".join(
        f"<a class='card course' href='/files?tab=materials&amp;course={quote(code)}'><span class='crumb'>{esc(code)}</span><b>{esc(title)}</b>"
        f"<span class='muted'>{sum(f['course'] == code for f in materials)} materials</span></a>" for code, title in courses)
    return (f"<div class='top'><div><h1>Hello, {esc(user['username'])}</h1><p>Here is what is new at the academy.</p></div>"
            f"{upload_button()}</div>{pending}{STRIP}"
            "<div class='tiles'>" + _tile(len(materials), "Course materials", "/files?tab=materials")
            + _tile(len(mine), "My files", "/files?tab=mine")
            + (_tile(len(work), "Student files", "/files?tab=work") if user["role"] != "student" else "")
            + f"<div class='card tile'>{storage}</div></div>"
            "<div class='grid'>" + _recent("Latest course materials", materials, "/files?tab=materials", "No materials yet.")
            + second + f"</div><h2>Courses</h2><div class='tiles'>{cards}</div>" + upload_dialog(user, courses))
