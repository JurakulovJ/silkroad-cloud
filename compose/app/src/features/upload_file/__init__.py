"""features/upload_file: the upload window, and streamed uploads with quota, disk-space and CSRF checks."""
import os
import uuid

from entities import audit, course, file, user
from shared.config import KINDS, MAX_UPLOAD, MB, MIN_FREE_FRACTION, QUOTA
from shared.lib import clean_filename, clean_text, esc, human, upload_disk, upload_path
from shared.security import csrf_ok

TITLE_MAX, DESCRIPTION_MAX = 120, 300
WHO_SEES = {
    "student": "Only you and the staff can open this file.",
    "staff": "Everyone with an account, including all students, can open this file.",
    "admin": "Files you upload as yourself are for admins only. On the Admin page you can upload for a staff member or student.",
}


def upload_button(label="Upload a file"):
    return f"<button type='button' data-open='upload'>{label}</button>"


def upload_dialog(current, courses, owner_options=""):
    """The window that asks what is being uploaded; app.js opens it and sends the file.
    owner_options adds the admin's user picker."""
    kinds = "".join(f"<option>{esc(k)}</option>" for k in KINDS[current["role"]])
    codes = "".join(f"<option value='{esc(code)}'>{esc(code)} - {esc(title)}</option>" for code, title in courses)
    owner = (f"<label for='up-owner'>Upload for</label><select id='up-owner' name='owner'>{owner_options}</select>"
             if owner_options else "")
    who = "The file belongs to the chosen user and counts against their quota." if owner_options else WHO_SEES[current["role"]]
    return (f"<dialog id='upload' class='modal' aria-labelledby='up-title'><form class='upload' data-csrf='{esc(current['csrf'])}'>"
            "<p class='crumb'>Files / Upload</p><h2 id='up-title'>What are you uploading?</h2>"
            "<label class='drop'><input type='file' name='file' required><b>Drop a file here, or click to choose</b>"
            "<span class='muted'>Max 100 MB per file</span></label>"
            f"<label for='up-name'>Title</label><input id='up-name' name='title' required maxlength='{TITLE_MAX}' placeholder='e.g. Week 3: lighting basics' autocomplete='off'>"
            f"<div class='row'><div><label for='up-kind'>Type</label><select id='up-kind' name='kind' required><option value=''>Choose...</option>{kinds}</select></div>"
            f"<div><label for='up-course'>Course</label><select id='up-course' name='course'><option value=''>No course (general)</option>{codes}</select></div></div>"
            f"<label for='up-text'>Description (optional)</label><input id='up-text' name='description' maxlength='{DESCRIPTION_MAX}' placeholder='What should people know about it?' autocomplete='off'>"
            f"{owner}<p class='who'>{who}</p><progress max='100' value='0' hidden></progress>"
            "<p class='status muted' role='status'></p>"
            "<div class='actions'><button type='button' class='light' data-close>Cancel</button><button>Upload</button></div></form></dialog>")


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
    title = clean_text(req.headers.get("X-Title"), TITLE_MAX) or name
    kind = clean_text(req.headers.get("X-Kind"), 20)
    code = clean_text(req.headers.get("X-Course"), 12)
    description = clean_text(req.headers.get("X-Description"), DESCRIPTION_MAX)
    if kind not in KINDS[current["role"]]:
        kind = "Other"
    if code not in [c for c, _ in course.list_titles(conn)]:
        code = ""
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
    file.create(conn, owner_id, current["id"], name, stored, length, title, kind, code, description)
    detail = f"{name} ({human(length)})"
    if owner_id != current["id"]:
        detail += f" for user id {owner_id}"
    audit.record(conn, current["username"], req.client_ip(), "upload", detail)
    conn.commit()                                # saved before the browser reloads the list
    req.json_reply(200, f"Uploaded {title}.")
