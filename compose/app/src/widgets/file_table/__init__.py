"""widgets/file_table: the list of files a user may see, with Open, Download and (where allowed) Delete."""
from entities.file import can_delete
from features.delete_file import delete_button
from shared.lib import esc, extension, human


def badge(f):
    return f"<span class='ext'>{esc(extension(f['name'])[:4] or 'file')}</span>"


def render(user, files, empty="No files yet."):
    if not files:
        return f"<p class='empty'>{esc(empty)}</p>"
    out = ["<div class='table-wrap'><table><tr><th>File</th><th>Type</th><th>Course</th><th>Owner</th><th>Size</th><th>Uploaded</th><th></th></tr>"]
    for f in files:
        by = f"<br><span class='muted'>by {esc(f['uploaded_by'])}</span>" if f["uploaded_by"] not in (f["owner"], "-") else ""
        delete = delete_button(f["id"], f["title"], user["csrf"]) if can_delete(user, f["owner_id"]) else ""
        out.append(f"<tr><td class='filename'><a class='file' href='/files/{f['id']}'>{badge(f)}<span>{esc(f['title'])}"
                   f"<small>{esc(f['name'])}</small></span></a></td>"
                   f"<td>{esc(f['kind'])}</td><td>{esc(f['course'] or '-')}</td>"
                   f"<td>{esc(f['owner'])} <span class='tag {esc(f['owner_role'])}'>{esc(f['owner_role'])}</span>{by}</td>"
                   f"<td>{human(f['size'])}</td><td>{esc(f['at'])}</td>"
                   f"<td><div class='tools'><a class='btn' href='/files/{f['id']}'>Open</a>"
                   f"<a class='btn' href='/files/{f['id']}/download'>Download</a>{delete}</div></td></tr>")
    return "".join(out) + "</table></div>"
