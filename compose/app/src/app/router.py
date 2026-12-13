"""app/router: maps URLs to pages and features. Every database error becomes a 503 page."""
import re

from features import auth, delete_file, download_file, manage_courses, manage_users, upload_file
from pages import admin, file_view, files, health, home, login, signup
from shared.db import DB_ERRORS, connect
from shared.http import BaseHandler
from shared.lib import esc
from shared.security import csrf_ok
from shared.ui import SCRIPT, STYLE
from widgets import layout


class Handler(BaseHandler):
    # Lower layers render pages through these two methods instead of importing the layout widget.
    def page(self, user, title, body, code=200, flash=None):
        self.send(code, layout.render(user, title, body, flash))

    def forbidden(self, user):
        self.page(user, "Forbidden", "<h1>Forbidden</h1><p>Your role does not allow this.</p>", 403)

    def unavailable(self, exc):
        self.page(None, "Unavailable", f"<h1>Database unavailable</h1><p>{esc(type(exc).__name__)}</p>", 503)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/health":
            return health.render(self)
        if path == "/static/style.css":
            return self.send(200, STYLE, "text/css; charset=utf-8")
        if path == "/static/app.js":
            return self.send(200, SCRIPT, "application/javascript; charset=utf-8")
        try:
            with connect() as conn:
                stream = self.route_get(conn, path)
        except DB_ERRORS as exc:
            return self.unavailable(exc)
        if stream:                               # sent only now, when the database connection is free again
            self.send_file(*stream)

    def route_get(self, conn, path):
        """Answers the request, or returns send_file() arguments for a file that is still to be sent."""
        user = auth.current_user(self, conn)
        if path == "/":
            return home.render(self, conn, user)
        if path == "/login":
            return login.render(self, user)
        if path == "/signup":
            return signup.render(self, user)
        if not user:
            return self.redirect("/login")
        if path == "/files":
            return files.render(self, conn, user)
        m = re.fullmatch(r"/files/(\d{1,9})(/open|/download)?", path)
        if m and m[2]:
            return download_file.handle(self, conn, user, int(m[1]), show=m[2] == "/open")
        if m:
            return file_view.render(self, conn, user, int(m[1]))
        if path == "/admin":
            return admin.render(self, conn, user) if user["role"] == "admin" else self.forbidden(user)
        self.page(user, "Not found", "<h1>Not found</h1>", 404)

    do_HEAD = do_GET  # same headers, no body (used by curl -I and monitoring)

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        try:
            with connect() as conn:
                if path == "/login":
                    return auth.login(self, conn)
                if path == "/signup":
                    return auth.signup(self, conn)
                user = auth.current_user(self, conn)
                if not user:
                    self.close_connection = True
                    return self.json_reply(401, "Log in first.") if path == "/upload" else self.redirect("/login")
                if path == "/upload":
                    return upload_file.handle(self, conn, user)
                f = self.form()
                if f is None or not csrf_ok(user["csrf"], f.get("csrf")):
                    return self.page(user, "Forbidden", "<h1>Request expired</h1><p>Reload the page and try again.</p>", 403)
                if path == "/logout":
                    return auth.logout(self, conn, user)
                m = re.fullmatch(r"/files/(\d+)/delete", path)
                if m:
                    return delete_file.handle(self, conn, user, int(m.group(1)))
                if path.startswith("/admin/"):
                    if user["role"] != "admin":
                        return self.forbidden(user)
                    if path == "/admin/courses":
                        return manage_courses.handle(self, conn, user, f)
                    m = re.fullmatch(r"/admin/users/(\d+)", path)
                    return manage_users.handle(self, conn, user, int(m.group(1)), f) if m else self.redirect("/admin")
                self.page(user, "Not found", "<h1>Not found</h1>", 404)
        except DB_ERRORS as exc:
            self.unavailable(exc)
