"""features/delete_file: owners and admins delete files; everyone else is refused and audited."""
from urllib.parse import quote

from entities import audit, file
from shared.lib import esc, remove_upload


def delete_button(file_id, name, csrf):
    return (f" <form method='post' action='/files/{file_id}/delete' data-confirm='Delete {esc(name)}?'>"
            f"<input type='hidden' name='csrf' value='{esc(csrf)}'><button class='danger'>Delete</button></form>")


def handle(req, conn, current, file_id):
    row = file.get(conn, file_id)
    if not row or not file.can_view(current, row[3], row[4]):
        return req.redirect("/files?err=File+not+found.")
    if not file.can_delete(current, row[3]):
        audit.record(conn, current["username"], req.client_ip(), "delete_denied", f"{row[0]} owned by {row[5]}")
        return req.redirect("/files?err=Your+role+cannot+delete+other+people's+files.")
    file.delete(conn, file_id)
    remove_upload(row[1])
    audit.record(conn, current["username"], req.client_ip(), "delete_file", f"{row[0]} owned by {row[5]}")
    req.redirect("/files?ok=" + quote(f"Deleted {row[0]}."))
