"""Silk Road Academy portal: accounts, role-based file sharing and an admin panel.

Roles (RBAC):
  student  uploads, downloads and deletes their own files; reads course materials
  staff    uploads course materials; reads all student work; deletes only their own files
  admin    everything: uploads for any user, deletes any file, manages users and courses
Signing up as staff creates a student account with a pending request that an admin approves.

Security: PBKDF2-SHA256 password hashes, password policy, lockout after 5 failed logins,
HttpOnly/Secure/SameSite=Strict session cookies, CSRF tokens, per-user upload quotas,
files stored under random names and always downloaded as attachments, audit log in the DB.

GET /health  JSON for monitoring: proves app -> db connectivity (200 ok / 503 degraded)
"""
import hashlib
import hmac
import html
import json
import os
import re
import secrets
import shutil
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, unquote

import psycopg
from psycopg_pool import PoolTimeout

MEDIA_DIR = os.environ.get("MEDIA_DIR", "/media")
UPLOAD_DIR = os.environ.get("UPLOAD_DIR", os.path.join(MEDIA_DIR, "uploads"))
ADMIN_PASSWORD_FILE = os.environ.get("ADMIN_PASSWORD_FILE", "")
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "1") == "1"
PORT = int(os.environ.get("PORT", "8000"))

MB = 1024 * 1024
MAX_UPLOAD = 100 * MB                                   # per file (Nginx allows 101 MB)
QUOTA = {"student": 300 * MB, "staff": 1024 * MB, "admin": None}
MIN_FREE_FRACTION = 0.10                                # keep 10 % of the media disk free
SESSION_SECONDS = 8 * 3600
LOCK_AFTER, LOCK_MINUTES = 5, 15
PBKDF2_ROUNDS = 600_000
ROLES = ("student", "staff", "admin")
USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,31}$")

SCHEMA = """
CREATE TABLE IF NOT EXISTS courses (
    id serial PRIMARY KEY, code text UNIQUE NOT NULL, title text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS users (
    id serial PRIMARY KEY,
    username text UNIQUE NOT NULL,
    password_hash text NOT NULL,
    role text NOT NULL CHECK (role IN ('student', 'staff', 'admin')),
    requested_role text CHECK (requested_role IN ('staff')),
    disabled boolean NOT NULL DEFAULT false,
    failed_logins int NOT NULL DEFAULT 0,
    locked_until timestamptz,
    created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS sessions (
    token_hash text PRIMARY KEY,
    user_id int NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    csrf text NOT NULL,
    expires_at timestamptz NOT NULL);
CREATE TABLE IF NOT EXISTS files (
    id serial PRIMARY KEY,
    owner_id int NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    uploaded_by int REFERENCES users(id) ON DELETE SET NULL,
    name text NOT NULL,
    stored text UNIQUE NOT NULL,
    size bigint NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS audit_log (
    id bigserial PRIMARY KEY,
    at timestamptz NOT NULL DEFAULT now(),
    actor text, ip text, action text NOT NULL, detail text);
"""


# ----------------------------------------------------------------------------- database
POOL = None


def make_pool():
    """Connection pool: reuses up to 10 connections instead of opening one per request (speed),
    and checks each connection before use so the app recovers after a database restart (stability)."""
    from psycopg_pool import ConnectionPool
    with open(os.environ["DB_PASSWORD_FILE"]) as f:
        password = f.read().strip()
    conninfo = psycopg.conninfo.make_conninfo(
        host=os.environ.get("DB_HOST", "db"), port=os.environ.get("DB_PORT", "5432"),
        dbname=os.environ["DB_NAME"], user=os.environ["DB_USER"], password=password, connect_timeout=3)
    return ConnectionPool(conninfo, min_size=2, max_size=10, timeout=5, open=True,
                          check=ConnectionPool.check_connection, name="portal")


def connect():
    """Borrow a pooled connection; the with-block commits on success and rolls back on error."""
    return POOL.connection()


def init_db():
    """Create tables if missing (works on an existing volume) and the first admin account."""
    for attempt in range(30):
        try:
            with connect() as conn:
                conn.execute(SCHEMA)
                if ADMIN_PASSWORD_FILE and os.path.exists(ADMIN_PASSWORD_FILE):
                    with open(ADMIN_PASSWORD_FILE) as f:
                        pw = f.read().strip()
                    cur = conn.execute(
                        "INSERT INTO users (username, password_hash, role) VALUES ('admin', %s, 'admin') "
                        "ON CONFLICT (username) DO NOTHING", (hash_password(pw),))
                    if cur.rowcount:
                        conn.execute("INSERT INTO audit_log (actor, action, detail) VALUES "
                                     "('system', 'create_admin', 'first admin account created')")
            return
        except (psycopg.OperationalError, PoolTimeout):
            time.sleep(2)
    raise SystemExit("database not reachable")


def audit(conn, actor, ip, action, detail=""):
    conn.execute("INSERT INTO audit_log (actor, ip, action, detail) VALUES (%s, %s, %s, %s)",
                 (actor, ip, action, detail[:500]))


# ----------------------------------------------------------------------------- passwords
def hash_password(pw):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, PBKDF2_ROUNDS)
    return f"pbkdf2_sha256${PBKDF2_ROUNDS}${salt.hex()}${digest.hex()}"


def check_password(pw, stored):
    try:
        _, rounds, salt, digest = stored.split("$")
        calc = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), int(rounds))
        return hmac.compare_digest(calc.hex(), digest)
    except ValueError:
        return False


DUMMY_HASH = hash_password(secrets.token_hex(8))    # equal timing for unknown usernames


def password_problem(pw, username):
    """Password policy (Part 5): 12-128 characters, 3 of 4 character classes, not the username."""
    if not 12 <= len(pw) <= 128:
        return "Password must be 12 to 128 characters long."
    classes = sum(bool(re.search(p, pw)) for p in (r"[a-z]", r"[A-Z]", r"[0-9]", r"[^A-Za-z0-9]"))
    if classes < 3:
        return "Password needs at least 3 of: lowercase, uppercase, digit, symbol."
    if username and username.lower() in pw.lower():
        return "Password must not contain the username."
    return None


# ----------------------------------------------------------------------------- helpers
def esc(v):
    return html.escape(str(v), quote=True)


def human(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def media_count():
    try:
        return len([n for n in os.listdir(MEDIA_DIR) if not n.startswith(".") and n != "uploads"])
    except OSError:
        return -1


def clean_filename(raw):
    name = os.path.basename(unquote(raw or "").replace("\\", "/"))
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip().lstrip(".")
    return (name or "file")[:150]


def can_view(user, owner_id, owner_role):
    return (user["role"] == "admin" or user["id"] == owner_id or owner_role == "staff"
            or (user["role"] == "staff" and owner_role == "student"))


def can_delete(user, owner_id):
    return user["role"] == "admin" or user["id"] == owner_id


STYLE = """
*{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,sans-serif;color:#1f2937;background:#f4f6fa}
header{background:#1e3a8a;color:#fff;padding:12px 24px;display:flex;gap:18px;align-items:center;flex-wrap:wrap}
header a{color:#fff;text-decoration:none;font-weight:600}header .brand{font-size:18px;margin-right:auto}
header form{margin:0}main{max-width:1100px;margin:24px auto;padding:0 16px}
h1{font-size:24px;margin:0 0 4px}h2{font-size:18px;margin:28px 0 8px}
.card{background:#fff;border:1px solid #dbe1ea;border-radius:10px;padding:18px 20px;margin-bottom:16px}
table{width:100%;border-collapse:collapse;background:#fff}th,td{padding:7px 9px;border-bottom:1px solid #e5e7eb;text-align:left;vertical-align:middle}
th{background:#f3f4f6;font-size:13px}td form{display:inline}
input,select,button{font:inherit;padding:6px 10px;border:1px solid #c7ced9;border-radius:6px}
button{background:#1e3a8a;color:#fff;border-color:#1e3a8a;cursor:pointer}button.danger{background:#b91c1c;border-color:#b91c1c}
button.light{background:#fff;color:#1e3a8a}label{display:block;margin:10px 0 4px;font-weight:600}
.msg{padding:10px 14px;border-radius:8px;margin-bottom:14px}.ok{background:#dcfce7}.err{background:#fee2e2}
.tag{display:inline-block;padding:1px 8px;border-radius:10px;font-size:12px;font-weight:700;background:#e0e7ff;color:#1e3a8a}
.tag.staff{background:#dcfce7;color:#166534}.tag.admin{background:#fee2e2;color:#991b1b}.muted{color:#6b7280;font-size:13px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px}
"""

SCRIPT = """
document.addEventListener('DOMContentLoaded', function () {
  document.querySelectorAll('form[data-confirm]').forEach(function (f) {
    f.addEventListener('submit', function (e) { if (!confirm(f.dataset.confirm)) e.preventDefault(); });
  });
  document.querySelectorAll('form.upload').forEach(function (f) {
    f.addEventListener('submit', function (e) {
      e.preventDefault();
      var file = f.querySelector('input[type=file]').files[0], out = f.querySelector('.status');
      if (!file) { out.textContent = 'Choose a file first.'; return; }
      var owner = f.querySelector('select[name=owner]'), x = new XMLHttpRequest();
      x.open('POST', '/upload');
      x.setRequestHeader('X-CSRF', f.dataset.csrf);
      x.setRequestHeader('X-Filename', encodeURIComponent(file.name));
      if (owner) x.setRequestHeader('X-Owner', owner.value);
      x.upload.onprogress = function (ev) {
        if (ev.lengthComputable) out.textContent = 'Uploading ' + Math.round(ev.loaded * 100 / ev.total) + '%';
      };
      x.onload = function () {
        var m;
        try { m = JSON.parse(x.responseText).message; }
        catch (_) { m = x.status === 413 ? 'File too large (max 100 MB).' : x.status === 429 ? 'Too many requests, wait a moment.' : 'Upload failed (' + x.status + ').'; }
        out.textContent = m;
        if (x.status === 200) setTimeout(function () { location.reload(); }, 700);
      };
      x.onerror = function () { out.textContent = 'Network error.'; };
      x.send(file);
    });
  });
});
"""


# ----------------------------------------------------------------------------- handler
class Handler(BaseHTTPRequestHandler):
    server_version = "portal"
    sys_version = ""
    protocol_version = "HTTP/1.1"

    # ---- plumbing
    def client_ip(self):
        return self.headers.get("X-Real-IP") or self.client_address[0]

    def send(self, code, body, ctype="text/html; charset=utf-8", headers=()):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def redirect(self, location, headers=()):
        self.send(303, "", headers=[("Location", location), *headers])

    def json_reply(self, code, message, **extra):
        self.send(code, json.dumps({"message": message, **extra}), "application/json")

    def form(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 65536:
            self.close_connection = True
            return None
        return {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode(errors="replace")).items()}

    def session(self, conn):
        token = None
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == "sid":
                token = v
        if not token:
            return None
        row = conn.execute(
            "SELECT u.id, u.username, u.role, u.requested_role, s.csrf, s.token_hash FROM sessions s "
            "JOIN users u ON u.id = s.user_id WHERE s.token_hash = %s AND s.expires_at > now() "
            "AND NOT u.disabled", (hashlib.sha256(token.encode()).hexdigest(),)).fetchone()
        if not row:
            return None
        return dict(zip(("id", "username", "role", "requested_role", "csrf", "token_hash"), row))

    def csrf_ok(self, user, supplied):
        return bool(supplied) and hmac.compare_digest(user["csrf"], supplied)

    def page(self, user, title, body, code=200, flash=None):
        nav = ['<a class="brand" href="/">Silk Road Academy</a>']
        if user:
            nav.append('<a href="/files">Files</a>')
            if user["role"] == "admin":
                nav.append('<a href="/admin">Admin</a>')
            nav.append(f'<span>{esc(user["username"])} <span class="tag {esc(user["role"])}">{esc(user["role"])}</span></span>')
            nav.append(f'<form method="post" action="/logout"><input type="hidden" name="csrf" value="{esc(user["csrf"])}">'
                       '<button class="light">Log out</button></form>')
        else:
            nav.append('<a href="/login">Log in</a><a href="/signup">Sign up</a>')
        msg = ""
        if flash:
            kind, text = flash
            msg = f'<div class="msg {kind}">{esc(text)}</div>'
        doc = ("<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
               "<meta name='viewport' content='width=device-width, initial-scale=1'>"
               f"<title>{esc(title)} - Silk Road Academy Portal</title>"
               "<link rel='stylesheet' href='/static/style.css'><script src='/static/app.js'></script></head>"
               f"<body><header>{''.join(nav)}</header><main>{msg}{body}</main></body></html>")
        self.send(code, doc)

    def flash_from_query(self):
        q = parse_qs(self.path.partition("?")[2])
        if "ok" in q:
            return ("ok", q["ok"][0][:200])
        if "err" in q:
            return ("err", q["err"][0][:200])
        return None

    # ---- dispatch
    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/health":
            return self.health()
        if path == "/static/style.css":
            return self.send(200, STYLE, "text/css; charset=utf-8")
        if path == "/static/app.js":
            return self.send(200, SCRIPT, "application/javascript; charset=utf-8")
        try:
            with connect() as conn:
                user = self.session(conn)
                if path == "/":
                    return self.home(conn, user)
                if path == "/login":
                    return self.page(user, "Log in", LOGIN_FORM, flash=self.flash_from_query())
                if path == "/signup":
                    return self.page(user, "Sign up", SIGNUP_FORM, flash=self.flash_from_query())
                if not user:
                    return self.redirect("/login")
                if path == "/files":
                    return self.files_page(conn, user)
                m = re.fullmatch(r"/files/(\d+)/download", path)
                if m:
                    return self.download(conn, user, int(m.group(1)))
                if path == "/admin":
                    return self.admin_page(conn, user) if user["role"] == "admin" else self.forbidden(user)
                self.page(user, "Not found", "<h1>Not found</h1>", 404)
        except (psycopg.Error, PoolTimeout) as exc:
            self.page(None, "Unavailable", f"<h1>Database unavailable</h1><p>{esc(type(exc).__name__)}</p>", 503)

    do_HEAD = do_GET  # same headers, no body (used by curl -I and monitoring)

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        try:
            with connect() as conn:
                if path == "/login":
                    return self.login(conn)
                if path == "/signup":
                    return self.signup(conn)
                user = self.session(conn)
                if not user:
                    self.close_connection = True
                    return self.json_reply(401, "Log in first.") if path == "/upload" else self.redirect("/login")
                if path == "/upload":
                    return self.upload(conn, user)
                f = self.form()
                if f is None or not self.csrf_ok(user, f.get("csrf")):
                    return self.page(user, "Forbidden", "<h1>Request expired</h1><p>Reload the page and try again.</p>", 403)
                if path == "/logout":
                    conn.execute("DELETE FROM sessions WHERE token_hash = %s", (user["token_hash"],))
                    audit(conn, user["username"], self.client_ip(), "logout")
                    return self.redirect("/login?ok=Logged+out.", [("Set-Cookie", self.cookie("", 0))])
                m = re.fullmatch(r"/files/(\d+)/delete", path)
                if m:
                    return self.delete_file(conn, user, int(m.group(1)))
                if path.startswith("/admin/"):
                    if user["role"] != "admin":
                        return self.forbidden(user)
                    return self.admin_action(conn, user, path, f)
                self.page(user, "Not found", "<h1>Not found</h1>", 404)
        except (psycopg.Error, PoolTimeout) as exc:
            self.page(None, "Unavailable", f"<h1>Database unavailable</h1><p>{esc(type(exc).__name__)}</p>", 503)

    def forbidden(self, user):
        self.page(user, "Forbidden", "<h1>Forbidden</h1><p>Your role does not allow this.</p>", 403)

    # ---- pages
    def health(self):
        try:
            with connect() as conn:
                n = conn.execute("SELECT count(*) FROM courses").fetchone()[0]
            self.send(200, json.dumps({"status": "ok", "db": "ok", "courses": n, "media_assets": media_count()}),
                      "application/json")
        except Exception as exc:  # report the failure class only, never details (pool timeouts too)
            self.send(503, json.dumps({"status": "degraded", "db": "error: " + type(exc).__name__}), "application/json")

    def home(self, conn, user):
        rows = conn.execute("SELECT code, title FROM courses ORDER BY code").fetchall()
        items = "".join(f"<li><b>{esc(c)}</b> - {esc(t)}</li>" for c, t in rows)
        intro = ("<p>Log in to share project files with your tutors, or sign up as a student or staff member.</p>"
                 if not user else f"<p>Welcome back, {esc(user['username'])}. Go to <a href='/files'>Files</a> to upload or download work.</p>")
        if user and user["requested_role"] == "staff":
            intro += "<p class='muted'>Your staff request is waiting for an administrator.</p>"
        body = (f"<h1>Silk Road Academy of Digital Arts</h1>{intro}<div class='card'><h2>Courses</h2>"
                f"<p>{len(rows)} courses loaded from PostgreSQL | media assets: {media_count()}</p><ul>{items}</ul></div>")
        self.page(user, "Home", body, flash=self.flash_from_query())

    def visible_files(self, conn, user):
        rows = conn.execute(
            "SELECT f.id, f.name, f.size, to_char(f.created_at, 'YYYY-MM-DD HH24:MI'), o.id, o.username, o.role, "
            "COALESCE(b.username, '-') FROM files f JOIN users o ON o.id = f.owner_id "
            "LEFT JOIN users b ON b.id = f.uploaded_by ORDER BY f.created_at DESC").fetchall()
        return [r for r in rows if can_view(user, r[4], r[6])]

    def file_table(self, user, rows):
        if not rows:
            return "<p class='muted'>No files yet.</p>"
        out = ["<table><tr><th>File</th><th>Owner</th><th>Size</th><th>Uploaded</th><th>By</th><th></th></tr>"]
        for fid, name, size, at, oid, owner, orole, by in rows:
            actions = f"<a href='/files/{fid}/download'>Download</a>"
            if can_delete(user, oid):
                actions += (f" <form method='post' action='/files/{fid}/delete' data-confirm='Delete {esc(name)}?'>"
                            f"<input type='hidden' name='csrf' value='{esc(user['csrf'])}'><button class='danger'>Delete</button></form>")
            out.append(f"<tr><td>{esc(name)}</td><td>{esc(owner)} <span class='tag {esc(orole)}'>{esc(orole)}</span></td>"
                       f"<td>{human(size)}</td><td>{esc(at)}</td><td>{esc(by)}</td><td>{actions}</td></tr>")
        return "".join(out) + "</table>"

    def files_page(self, conn, user):
        used = conn.execute("SELECT COALESCE(sum(size), 0) FROM files WHERE owner_id = %s", (user["id"],)).fetchone()[0]
        quota = QUOTA[user["role"]]
        usage = f"You use {human(used)}" + (f" of {human(quota)}." if quota else " (no quota for admins).")
        rules = {
            "student": "You can upload files, download and delete your own files, and download course materials from staff.",
            "staff": "Your uploads are course materials that every user can download. You can download all student work, "
                     "but you can only delete your own files.",
            "admin": "You can see, upload and delete every file. Use the Admin page to upload on behalf of a user.",
        }[user["role"]]
        rows = self.visible_files(conn, user)
        body = (f"<h1>Files</h1><p>{rules}</p><div class='card'><h2>Upload a file</h2>"
                f"<form class='upload' data-csrf='{esc(user['csrf'])}'><input type='file' required> "
                f"<button>Upload</button> <span class='status muted'>Max 100 MB per file. {esc(usage)}</span></form></div>"
                f"<h2>Files you can see ({len(rows)})</h2>{self.file_table(user, rows)}")
        self.page(user, "Files", body, flash=self.flash_from_query())

    def admin_page(self, conn, user):
        csrf = f"<input type='hidden' name='csrf' value='{esc(user['csrf'])}'>"
        users = conn.execute(
            "SELECT u.id, u.username, u.role, u.requested_role, u.disabled, u.locked_until > now(), "
            "to_char(u.created_at, 'YYYY-MM-DD'), count(f.id), COALESCE(sum(f.size), 0) FROM users u "
            "LEFT JOIN files f ON f.owner_id = u.id GROUP BY u.id ORDER BY u.role, u.username").fetchall()
        pending = [u for u in users if u[3] == "staff"]
        parts = ["<h1>Administration</h1>"]
        if pending:
            parts.append("<div class='card'><h2>Staff requests waiting for approval</h2><table><tr><th>User</th><th>Signed up</th><th></th></tr>")
            for uid, name, *_rest in pending:
                parts.append(f"<tr><td>{esc(name)}</td><td>{esc(_rest[4])}</td><td>"
                             f"<form method='post' action='/admin/users/{uid}'>{csrf}<input type='hidden' name='action' value='approve'><button>Approve as staff</button></form> "
                             f"<form method='post' action='/admin/users/{uid}'>{csrf}<input type='hidden' name='action' value='reject'><button class='light'>Keep as student</button></form></td></tr>")
            parts.append("</table></div>")
        parts.append("<div class='card'><h2>Users</h2><table><tr><th>User</th><th>Role</th><th>Status</th><th>Files</th><th>Change role</th><th></th></tr>")
        for uid, name, role, req, disabled, locked, created, nfiles, size in users:
            status = "disabled" if disabled else ("locked (failed logins)" if locked else "active")
            if uid == user["id"]:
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
            parts.append(f"<tr><td>{esc(name)}</td><td><span class='tag {esc(role)}'>{esc(role)}</span></td><td>{status}</td>"
                         f"<td>{nfiles} ({human(size)})</td><td>{role_form}</td><td>{tools}</td></tr>")
        parts.append("</table></div>")
        owners = "".join(f"<option value='{u[0]}'>{esc(u[1])} ({esc(u[2])})</option>" for u in users if not u[4])
        parts.append(f"<div class='card'><h2>Upload on behalf of a user</h2><form class='upload' data-csrf='{esc(user['csrf'])}'>"
                     f"<select name='owner'>{owners}</select> <input type='file' required> <button>Upload</button> "
                     "<span class='status muted'>The file belongs to the chosen user and counts against their quota.</span></form>"
                     "<p class='muted'>All files, with delete buttons, are on the <a href='/files'>Files</a> page.</p></div>")
        courses = conn.execute("SELECT id, code, title FROM courses ORDER BY code").fetchall()
        parts.append("<div class='grid'><div class='card'><h2>Courses</h2><table><tr><th>Code</th><th>Title</th><th></th></tr>")
        for cid, code, title in courses:
            parts.append(f"<tr><td>{esc(code)}</td><td>{esc(title)}</td><td><form method='post' action='/admin/courses' "
                         f"data-confirm='Delete course {esc(code)}?'>{csrf}<input type='hidden' name='action' value='delete'>"
                         f"<input type='hidden' name='id' value='{cid}'><button class='danger'>Delete</button></form></td></tr>")
        parts.append(f"</table><form method='post' action='/admin/courses'>{csrf}<input type='hidden' name='action' value='add'>"
                     "<label>New course</label><input name='code' placeholder='AN310' required maxlength='12'> "
                     "<input name='title' placeholder='Title' required maxlength='120'> <button>Add</button></form></div>")
        stats = conn.execute(
            "SELECT (SELECT count(*) FROM users), (SELECT count(*) FROM files), (SELECT COALESCE(sum(size),0) FROM files), "
            "(SELECT count(*) FROM courses), (SELECT count(*) FROM sessions WHERE expires_at > now()), "
            "pg_size_pretty(pg_database_size(current_database())), version()").fetchone()
        try:
            du = shutil.disk_usage(UPLOAD_DIR)
            disk = f"{human(du.used)} used of {human(du.total)}"
        except OSError:
            disk = "unavailable"
        parts.append(f"<div class='card'><h2>Database and storage</h2><table>"
                     f"<tr><td>Users</td><td>{stats[0]}</td></tr><tr><td>Files</td><td>{stats[1]} ({human(stats[2])})</td></tr>"
                     f"<tr><td>Courses</td><td>{stats[3]}</td></tr><tr><td>Active sessions</td><td>{stats[4]}</td></tr>"
                     f"<tr><td>Database size</td><td>{esc(stats[5])}</td></tr><tr><td>Media disk</td><td>{esc(disk)}</td></tr>"
                     f"<tr><td>Server</td><td class='muted'>{esc(stats[6].split(' on ')[0])}</td></tr></table></div></div>")
        log = conn.execute("SELECT to_char(at, 'MM-DD HH24:MI:SS'), COALESCE(actor, '-'), COALESCE(ip, '-'), action, "
                           "COALESCE(detail, '') FROM audit_log ORDER BY id DESC LIMIT 60").fetchall()
        parts.append("<div class='card'><h2>Audit log (latest 60)</h2><table><tr><th>Time</th><th>User</th><th>IP</th><th>Action</th><th>Detail</th></tr>")
        parts += [f"<tr><td>{esc(a)}</td><td>{esc(b)}</td><td>{esc(c)}</td><td>{esc(d)}</td><td>{esc(e)}</td></tr>" for a, b, c, d, e in log]
        parts.append("</table></div>")
        self.page(user, "Admin", "".join(parts), flash=self.flash_from_query())

    # ---- account actions
    def cookie(self, token, max_age):
        return (f"sid={token}; Path=/; Max-Age={max_age}; HttpOnly; SameSite=Strict"
                + ("; Secure" if COOKIE_SECURE else ""))

    def start_session(self, conn, uid):
        token = secrets.token_urlsafe(32)
        conn.execute("DELETE FROM sessions WHERE expires_at < now()")
        conn.execute("INSERT INTO sessions (token_hash, user_id, csrf, expires_at) VALUES "
                     "(%s, %s, %s, now() + make_interval(secs => %s))",
                     (hashlib.sha256(token.encode()).hexdigest(), uid, secrets.token_urlsafe(24), SESSION_SECONDS))
        return self.cookie(token, SESSION_SECONDS)

    def login(self, conn):
        f = self.form() or {}
        name, pw, ip = f.get("username", "").strip().lower(), f.get("password", ""), self.client_ip()
        row = conn.execute("SELECT id, password_hash, disabled, locked_until > now(), "
                           "ceil(extract(epoch FROM locked_until - now()) / 60) FROM users WHERE username = %s",
                           (name,)).fetchone()
        if not row:
            check_password(pw, DUMMY_HASH)
            audit(conn, name[:40], ip, "login_fail", "unknown user")
            return self.redirect("/login?err=Wrong+username+or+password.")
        uid, stored, disabled, locked, minutes = row
        if locked:
            audit(conn, name, ip, "login_blocked", "account locked")
            return self.redirect(f"/login?err=Account+locked+after+{LOCK_AFTER}+failed+logins.+Try+again+in+{int(minutes)}+min.")
        if not check_password(pw, stored):
            fails = conn.execute("UPDATE users SET failed_logins = failed_logins + 1 WHERE id = %s RETURNING failed_logins",
                                 (uid,)).fetchone()[0]
            if fails >= LOCK_AFTER:
                conn.execute("UPDATE users SET failed_logins = 0, locked_until = now() + make_interval(mins => %s) "
                             "WHERE id = %s", (LOCK_MINUTES, uid))
                audit(conn, name, ip, "lockout", f"{LOCK_AFTER} failed logins, locked {LOCK_MINUTES} min")
            else:
                audit(conn, name, ip, "login_fail", f"failed attempt {fails}")
            return self.redirect("/login?err=Wrong+username+or+password.")
        if disabled:
            audit(conn, name, ip, "login_blocked", "account disabled")
            return self.redirect("/login?err=This+account+is+disabled.+Contact+an+administrator.")
        conn.execute("UPDATE users SET failed_logins = 0, locked_until = NULL WHERE id = %s", (uid,))
        audit(conn, name, ip, "login_ok")
        self.redirect("/files", [("Set-Cookie", self.start_session(conn, uid))])

    def signup(self, conn):
        f = self.form() or {}
        name, pw, pw2 = f.get("username", "").strip().lower(), f.get("password", ""), f.get("password2", "")
        want = f.get("role", "student")
        if not USERNAME_RE.match(name):
            return self.redirect("/signup?err=Username:+3-32+characters,+lowercase+letters,+digits,+dot,+dash,+underscore.")
        if pw != pw2:
            return self.redirect("/signup?err=The+two+passwords+do+not+match.")
        problem = password_problem(pw, name)
        if problem:
            return self.redirect("/signup?err=" + quote(problem))
        if want not in ("student", "staff"):
            want = "student"
        try:
            uid = conn.execute("INSERT INTO users (username, password_hash, role, requested_role) VALUES "
                               "(%s, %s, 'student', %s) RETURNING id",
                               (name, hash_password(pw), "staff" if want == "staff" else None)).fetchone()[0]
        except psycopg.errors.UniqueViolation:
            return self.redirect("/signup?err=That+username+is+taken.")
        audit(conn, name, self.client_ip(), "signup", "requested staff" if want == "staff" else "student")
        note = ("Account+created.+You+are+a+student+until+an+administrator+approves+your+staff+request."
                if want == "staff" else "Account+created.+Welcome!")
        self.redirect(f"/files?ok={note}", [("Set-Cookie", self.start_session(conn, uid))])

    # ---- files
    def upload(self, conn, user):
        self.close_connection = True          # never reuse a connection after a partial body
        try:
            length = int(self.headers.get("Content-Length") or -1)
        except ValueError:
            length = -1
        if not self.csrf_ok(user, self.headers.get("X-CSRF")):
            return self.json_reply(403, "Request expired: reload the page.")
        if length <= 0:
            return self.json_reply(411, "Empty upload.")
        if length > MAX_UPLOAD:
            return self.json_reply(413, "File too large (max 100 MB).")
        owner_id, owner_role = user["id"], user["role"]
        if self.headers.get("X-Owner"):
            if user["role"] != "admin":
                return self.json_reply(403, "Only admins can upload for another user.")
            row = conn.execute("SELECT id, role FROM users WHERE id = %s AND NOT disabled",
                               (int(self.headers["X-Owner"]),)).fetchone()
            if not row:
                return self.json_reply(404, "No such user.")
            owner_id, owner_role = row
        used = conn.execute("SELECT COALESCE(sum(size), 0) FROM files WHERE owner_id = %s", (owner_id,)).fetchone()[0]
        quota = QUOTA[owner_role]
        if quota and used + length > quota:
            return self.json_reply(413, f"Quota exceeded: {human(used)} of {human(quota)} used.")
        du = shutil.disk_usage(UPLOAD_DIR)
        if du.free - length < du.total * MIN_FREE_FRACTION:
            return self.json_reply(507, "The media disk is nearly full. Ask an administrator.")
        name, stored = clean_filename(self.headers.get("X-Filename")), uuid.uuid4().hex
        tmp, final = os.path.join(UPLOAD_DIR, "." + stored), os.path.join(UPLOAD_DIR, stored)
        remaining = length
        try:
            with open(tmp, "wb") as out:
                while remaining:
                    chunk = self.rfile.read(min(remaining, MB))
                    if not chunk:
                        raise ConnectionError("upload interrupted")
                    out.write(chunk)
                    remaining -= len(chunk)
            os.replace(tmp, final)
        except (OSError, ConnectionError):
            if os.path.exists(tmp):
                os.remove(tmp)
            return self.json_reply(400, "Upload interrupted.")
        conn.execute("INSERT INTO files (owner_id, uploaded_by, name, stored, size) VALUES (%s, %s, %s, %s, %s)",
                     (owner_id, user["id"], name, stored, length))
        detail = f"{name} ({human(length)})"
        if owner_id != user["id"]:
            detail += f" for user id {owner_id}"
        audit(conn, user["username"], self.client_ip(), "upload", detail)
        self.json_reply(200, f"Uploaded {name}.")

    def file_row(self, conn, fid):
        return conn.execute("SELECT f.name, f.stored, f.size, f.owner_id, o.role, o.username FROM files f "
                            "JOIN users o ON o.id = f.owner_id WHERE f.id = %s", (fid,)).fetchone()

    def download(self, conn, user, fid):
        row = self.file_row(conn, fid)
        if not row or not can_view(user, row[3], row[4]):
            return self.page(user, "Not found", "<h1>File not found</h1>", 404)
        name, stored, size = row[0], row[1], row[2]
        path = os.path.join(UPLOAD_DIR, stored)
        if not os.path.exists(path):
            return self.page(user, "Missing", "<h1>File missing on disk</h1><p>Restore it from a backup.</p>", 410)
        audit(conn, user["username"], self.client_ip(), "download", name)
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(os.path.getsize(path)))
        self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(name)}")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            with open(path, "rb") as fh:
                shutil.copyfileobj(fh, self.wfile, MB)

    def delete_file(self, conn, user, fid):
        row = self.file_row(conn, fid)
        if not row or not can_view(user, row[3], row[4]):
            return self.redirect("/files?err=File+not+found.")
        if not can_delete(user, row[3]):
            audit(conn, user["username"], self.client_ip(), "delete_denied", f"{row[0]} owned by {row[5]}")
            return self.redirect("/files?err=Your+role+cannot+delete+other+people's+files.")
        conn.execute("DELETE FROM files WHERE id = %s", (fid,))
        try:
            os.remove(os.path.join(UPLOAD_DIR, row[1]))
        except FileNotFoundError:
            pass
        audit(conn, user["username"], self.client_ip(), "delete_file", f"{row[0]} owned by {row[5]}")
        self.redirect("/files?ok=" + quote(f"Deleted {row[0]}."))

    # ---- admin
    def admin_action(self, conn, user, path, f):
        ip, action = self.client_ip(), f.get("action", "")
        if path == "/admin/courses":
            if action == "add":
                code, title = f.get("code", "").strip().upper()[:12], f.get("title", "").strip()[:120]
                if not re.fullmatch(r"[A-Z0-9]{2,12}", code) or not title:
                    return self.redirect("/admin?err=Course+code:+2-12+letters+or+digits,+and+a+title.")
                try:
                    conn.execute("INSERT INTO courses (code, title) VALUES (%s, %s)", (code, title))
                except psycopg.errors.UniqueViolation:
                    return self.redirect("/admin?err=That+course+code+exists.")
                audit(conn, user["username"], ip, "add_course", f"{code} {title}")
                return self.redirect("/admin?ok=Course+added.")
            if action == "delete":
                row = conn.execute("DELETE FROM courses WHERE id = %s RETURNING code", (int(f.get("id", 0)),)).fetchone()
                if row:
                    audit(conn, user["username"], ip, "delete_course", row[0])
                return self.redirect("/admin?ok=Course+deleted.")
            return self.redirect("/admin")
        m = re.fullmatch(r"/admin/users/(\d+)", path)
        if not m:
            return self.redirect("/admin")
        uid = int(m.group(1))
        target = conn.execute("SELECT username, role FROM users WHERE id = %s", (uid,)).fetchone()
        if not target:
            return self.redirect("/admin?err=No+such+user.")
        if uid == user["id"]:
            return self.redirect("/admin?err=You+cannot+change+your+own+account+here.")
        name = target[0]
        if action == "approve":
            conn.execute("UPDATE users SET role = 'staff', requested_role = NULL WHERE id = %s", (uid,))
            audit(conn, user["username"], ip, "approve_staff", name)
            return self.redirect("/admin?ok=" + quote(f"{name} is now staff."))
        if action == "reject":
            conn.execute("UPDATE users SET requested_role = NULL WHERE id = %s", (uid,))
            audit(conn, user["username"], ip, "reject_staff", name)
            return self.redirect("/admin?ok=" + quote(f"{name} stays a student."))
        if action == "role" and f.get("role") in ROLES:
            conn.execute("UPDATE users SET role = %s, requested_role = NULL WHERE id = %s", (f["role"], uid))
            conn.execute("DELETE FROM sessions WHERE user_id = %s", (uid,))     # new rights apply at next login
            audit(conn, user["username"], ip, "set_role", f"{name}: {target[1]} -> {f['role']}")
            return self.redirect("/admin?ok=" + quote(f"{name} is now {f['role']}."))
        if action in ("disable", "enable"):
            conn.execute("UPDATE users SET disabled = %s WHERE id = %s", (action == "disable", uid))
            if action == "disable":
                conn.execute("DELETE FROM sessions WHERE user_id = %s", (uid,))
            audit(conn, user["username"], ip, action, name)
            return self.redirect("/admin?ok=" + quote(f"{name} {action}d."))
        if action == "unlock":
            conn.execute("UPDATE users SET failed_logins = 0, locked_until = NULL WHERE id = %s", (uid,))
            audit(conn, user["username"], ip, "unlock", name)
            return self.redirect("/admin?ok=" + quote(f"{name} unlocked."))
        if action == "delete":
            stored = [r[0] for r in conn.execute("SELECT stored FROM files WHERE owner_id = %s", (uid,)).fetchall()]
            conn.execute("DELETE FROM users WHERE id = %s", (uid,))
            for s in stored:
                try:
                    os.remove(os.path.join(UPLOAD_DIR, s))
                except FileNotFoundError:
                    pass
            audit(conn, user["username"], ip, "delete_user", f"{name} and {len(stored)} files")
            return self.redirect("/admin?ok=" + quote(f"Deleted {name} and {len(stored)} files."))
        self.redirect("/admin")

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.client_ip(), fmt % args), flush=True)


LOGIN_FORM = """<div class='card' style='max-width:420px'><h1>Log in</h1>
<form method='post' action='/login'><label>Username</label><input name='username' required autocomplete='username'>
<label>Password</label><input name='password' type='password' required autocomplete='current-password'>
<p><button>Log in</button></p></form><p class='muted'>No account? <a href='/signup'>Sign up</a>.
Five wrong passwords lock the account for 15 minutes.</p></div>"""

SIGNUP_FORM = """<div class='card' style='max-width:460px'><h1>Sign up</h1>
<form method='post' action='/signup'><label>Username</label>
<input name='username' required pattern='[a-z0-9][a-z0-9._\\-]{2,31}' title='3-32 lowercase letters, digits, dot, dash or underscore' autocomplete='username'>
<label>Password</label><input name='password' type='password' required minlength='12' autocomplete='new-password'>
<label>Repeat password</label><input name='password2' type='password' required minlength='12' autocomplete='new-password'>
<label>I am</label><select name='role'><option value='student'>a student</option>
<option value='staff'>staff (needs administrator approval)</option></select>
<p><button>Create account</button></p></form>
<p class='muted'>Password: at least 12 characters with 3 of lowercase, uppercase, digit and symbol, not containing your username.</p></div>"""


if __name__ == "__main__":
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    POOL = make_pool()
    init_db()
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    server.daemon_threads = True
    server.serve_forever()
