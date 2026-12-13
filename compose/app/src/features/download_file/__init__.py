"""features/download_file: permission-checked downloads, and showing safe file types in the browser."""
import os

from entities import audit, file
from shared.lib import upload_path


def handle(req, conn, current, file_id, show=False):
    """Returns send_file() arguments; the router streams the file after the database connection is released,
    so slow downloads do not use up the pool and the audit entry is saved even if the transfer is cut off."""
    f = file.get_visible(conn, current, file_id)
    if not f:
        return req.page(current, "Not found", "<h1>File not found</h1>", 404)
    path = upload_path(f["stored"])
    if not os.path.exists(path):
        return req.page(current, "Missing", "<h1>File missing on disk</h1><p>Restore it from a backup.</p>", 410)
    ctype = file.open_type(f["name"]) if show else None
    log = audit.record_once if req.headers.get("Range") else audit.record
    log(conn, current["username"], req.client_ip(), "open" if ctype else "download", f["name"])
    return path, f["name"], ctype
