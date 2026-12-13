"""features/delete_file: owners and admins delete files; everyone else is refused and audited."""
from urllib.parse import quote

from entities import audit, file
from shared.lib import esc, remove_upload


def delete_button(file_id, title, csrf):
    return (f"<form method='post' action='/files/{file_id}/delete' data-confirm='Delete &quot;{esc(title)}&quot;? This cannot be undone.'>"
            f"<input type='hidden' name='csrf' value='{esc(csrf)}'><button class='danger'>Delete</button></form>")


def handle(req, conn, current, file_id):
    f = file.get_visible(conn, current, file_id)
    if not f:
        return req.redirect("/files?err=File+not+found.")
    if not file.can_delete(current, f["owner_id"]):
        audit.record(conn, current["username"], req.client_ip(), "delete_denied", f"{f['name']} owned by {f['owner']}")
        return req.redirect("/files?err=Your+role+cannot+delete+other+people's+files.")
    file.delete(conn, file_id)
    audit.record(conn, current["username"], req.client_ip(), "delete_file", f"{f['name']} owned by {f['owner']}")
    conn.commit()                                # the row goes first: a failed commit must not lose the file
    remove_upload(f["stored"])
    req.redirect("/files?ok=" + quote(f"Deleted {f['title']}."))
