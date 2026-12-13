"""shared/lib: small text, size and storage helpers."""
import html
import os
import re
import shutil
from urllib.parse import unquote

from shared.config import MEDIA_DIR, UPLOAD_DIR


def esc(v):
    return html.escape(str(v), quote=True)


def human(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def clean_filename(raw):
    name = os.path.basename(unquote(raw or "").replace("\\", "/"))
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip().lstrip(".")
    return (name or "file")[:150]


def clean_text(raw, limit):
    """One line of plain text from a percent-encoded request header."""
    return re.sub(r"[\x00-\x1f\x7f]+", " ", unquote(raw or "")).strip()[:limit]


def extension(name):
    return os.path.splitext(name)[1][1:].lower()


def media_count():
    try:
        return len([n for n in os.listdir(MEDIA_DIR) if not n.startswith(".") and n != "uploads"])
    except OSError:
        return -1


def upload_path(stored):
    return os.path.join(UPLOAD_DIR, stored)


def remove_upload(stored):
    try:
        os.remove(upload_path(stored))
    except FileNotFoundError:
        pass


def upload_disk():
    return shutil.disk_usage(UPLOAD_DIR)
