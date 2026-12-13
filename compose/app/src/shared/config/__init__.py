"""shared/config: settings from the environment and the portal's fixed limits."""
import os
import re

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
