"""features/upload_file: streamed uploads with quota, disk-space and CSRF checks."""
import os
import uuid

from entities import audit, file, user
from shared.config import MAX_UPLOAD, MB, MIN_FREE_FRACTION, QUOTA
from shared.lib import clean_filename, esc, human, upload_disk, upload_path
from shared.security import csrf_ok


def upload_form(csrf, status, owner_options=""):
    """The upload form; app.js sends the file with a progress bar. owner_options adds the admin's user picker."""
    owner = f"<select name='owner'>{owner_options}</select> " if owner_options else ""
    return (f"<form class='upload' data-csrf='{esc(csrf)}'>{owner}<input type='file' required> "
            f"<button>Upload</button> <span class='status muted'>{status}</span></form>")


def handle(req, conn, current):
    req.close_connection = True          # never reuse a connection after a partial body
    try:
        length = int(req.headers.get("Content-Length") or -1)
    except ValueError:
        length = -1
    if not csrf_ok(current["csrf"], req.headers.get("X-CSRF")):
        return req.json_reply(403, "Request expired: reload the page.")
    if length <= 0:
        return req.json_reply(411, "Empty upload.")
    if length > MAX_UPLOAD:
        return req.json_reply(413, "File too large (max 100 MB).")
    owner_id, owner_role = current["id"], current["role"]
    if req.headers.get("X-Owner"):
        if current["role"] != "admin":
            return req.json_reply(403, "Only admins can upload for another user.")
        row = user.get_active(conn, int(req.headers["X-Owner"]))
        if not row:
            return req.json_reply(404, "No such user.")
        owner_id, owner_role = row
    used = file.used_bytes(conn, owner_id)
    quota = QUOTA[owner_role]
    if quota and used + length > quota:
        return req.json_reply(413, f"Quota exceeded: {human(used)} of {human(quota)} used.")
    du = upload_disk()
    if du.free - length < du.total * MIN_FREE_FRACTION:
        return req.json_reply(507, "The media disk is nearly full. Ask an administrator.")
    name, stored = clean_filename(req.headers.get("X-Filename")), uuid.uuid4().hex
    tmp, final = upload_path("." + stored), upload_path(stored)
    remaining = length
    try:
        with open(tmp, "wb") as out:
            while remaining:
                chunk = req.rfile.read(min(remaining, MB))
                if not chunk:
                    raise ConnectionError("upload interrupted")
                out.write(chunk)
                remaining -= len(chunk)
        os.replace(tmp, final)
    except (OSError, ConnectionError):
        if os.path.exists(tmp):
            os.remove(tmp)
        return req.json_reply(400, "Upload interrupted.")
    file.create(conn, owner_id, current["id"], name, stored, length)
    detail = f"{name} ({human(length)})"
    if owner_id != current["id"]:
        detail += f" for user id {owner_id}"
    audit.record(conn, current["username"], req.client_ip(), "upload", detail)
    req.json_reply(200, f"Uploaded {name}.")
