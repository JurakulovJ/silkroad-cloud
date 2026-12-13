"""widgets/file_table: the list of files a user may see, with Download and (where allowed) Delete."""
from entities.file import can_delete
from features.delete_file import delete_button
from shared.lib import esc, human


def render(user, rows):
    if not rows:
        return "<p class='muted'>No files yet.</p>"
    out = ["<div class='table-wrap'><table><tr><th>File</th><th>Owner</th><th>Size</th><th>Uploaded</th><th>By</th><th></th></tr>"]
    for fid, name, size, at, oid, owner, orole, by in rows:
        actions = f"<a href='/files/{fid}/download'>Download</a>"
        if can_delete(user, oid):
            actions += delete_button(fid, name, user["csrf"])
        out.append(f"<tr><td class='filename'>{esc(name)}</td><td>{esc(owner)} <span class='tag {esc(orole)}'>{esc(orole)}</span></td>"
                   f"<td>{human(size)}</td><td>{esc(at)}</td><td>{esc(by)}</td><td>{actions}</td></tr>")
    return "".join(out) + "</table></div>"
