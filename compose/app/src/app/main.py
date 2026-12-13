"""Silk Road Academy portal - entry point.

Code layout follows Feature-Sliced Design; each layer imports only from the layers below it:
  app       startup and URL routing
  pages     one module per screen (home, login, signup, files, admin, health)
  widgets   reusable page blocks (layout shell, file table)
  features  user actions (auth, upload/download/delete file, manage users, manage courses)
  entities  data and rules of user, session, file, course, audit
  shared    config, database pool, security, HTTP plumbing, CSS/JS

Roles (RBAC):
  student  uploads, downloads and deletes their own files; reads course materials
  staff    uploads course materials; reads all student work; deletes only their own files
  admin    everything: uploads for any user, deletes any file, manages users and courses
"""
import os
import time
from http.server import ThreadingHTTPServer

from app.router import Handler
from entities import audit, user
from shared import db
from shared.config import ADMIN_PASSWORD_FILE, PORT, UPLOAD_DIR
from shared.security import hash_password


def init_db():
    """Create tables if missing (works on an existing volume) and the first admin account."""
    for _ in range(30):
        try:
            with db.connect() as conn:
                conn.execute(db.SCHEMA)
                if ADMIN_PASSWORD_FILE and os.path.exists(ADMIN_PASSWORD_FILE):
                    with open(ADMIN_PASSWORD_FILE) as f:
                        pw = f.read().strip()
                    if user.create_first_admin(conn, hash_password(pw)):
                        audit.record(conn, "system", None, "create_admin", "first admin account created")
            return
        except db.DB_ERRORS:
            time.sleep(2)
    raise SystemExit("database not reachable")


def main():
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    db.open_pool()
    init_db()
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    server.daemon_threads = True
    server.serve_forever()


if __name__ == "__main__":
    main()
