"""pages/home: welcome text and the course list."""
from entities import course
from shared.lib import esc, media_count
from shared.ui import SCENE


def render(req, conn, user):
    rows = course.list_titles(conn)
    items = "".join(f"<li><b>{esc(c)}</b> - {esc(t)}</li>" for c, t in rows)
    intro = ("<p>Log in to share project files with your tutors, or sign up as a student or staff member.</p>"
             if not user else f"<p>Welcome back, {esc(user['username'])}. Go to <a href='/files'>Files</a> to upload or download work.</p>")
    if user and user["requested_role"] == "staff":
        intro += "<p class='muted'>Your staff request is waiting for an administrator.</p>"
    body = (f"<h1>Silk Road Academy of Digital Arts</h1>{intro}<div class='card'><h2>Courses</h2>"
            f"<p>{len(rows)} courses loaded from PostgreSQL | media assets: {media_count()}</p><ul>{items}</ul></div>{'' if user else SCENE}")
    req.page(user, "Home", body, flash=req.flash_from_query())
