"""pages/files: upload form, quota usage and every file the user may see."""
from entities import file
from features.upload_file import upload_form
from shared.config import QUOTA
from shared.lib import esc, human
from widgets import file_table

RULES = {
    "student": "You can upload files, download and delete your own files, and download course materials from staff.",
    "staff": "Your uploads are course materials that every user can download. You can download all student work, "
             "but you can only delete your own files.",
    "admin": "You can see, upload and delete every file. Use the Admin page to upload on behalf of a user.",
}


def render(req, conn, user):
    used = file.used_bytes(conn, user["id"])
    quota = QUOTA[user["role"]]
    usage = f"You use {human(used)}" + (f" of {human(quota)}." if quota else " (no quota for admins).")
    rows = file.list_visible(conn, user)
    body = (f"<h1>Files</h1><p>{RULES[user['role']]}</p><div class='card'><h2>Upload a file</h2>"
            f"{upload_form(user['csrf'], 'Max 100 MB per file. ' + esc(usage))}</div>"
            f"<h2>Files you can see ({len(rows)})</h2>{file_table.render(user, rows)}")
    req.page(user, "Files", body, flash=req.flash_from_query())
