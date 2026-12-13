"""pages/file_view: one file with its details, shown on the page where the browser can do that safely."""
from entities import file
from features.delete_file import delete_button
from shared.lib import esc, human


def _viewer(f, ctype):
    src = f"/files/{f['id']}/open"
    group = (ctype or "").split("/")[0]
    if group == "image":
        return f"<a class='viewer' href='{src}' target='_blank'><img src='{src}' alt='{esc(f['title'])}'></a>"
    if group in ("video", "audio"):
        return f"<div class='viewer'><{group} src='{src}' controls preload='metadata'></{group}></div>"
    if ctype:
        return f"<div class='viewer none'><p>This file opens in a new tab.</p><a class='btn main' href='{src}' target='_blank'>Open file</a></div>"
    return "<div class='viewer none'><p>Your browser cannot show this type of file. Download it to open it in its own program.</p></div>"


def render(req, conn, user, file_id):
    f = file.get_visible(conn, user, file_id)
    if not f:
        return req.page(user, "Not found", "<h1>File not found</h1><p><a href='/files'>Back to files</a></p>", 404)
    facts = (("Type", f["kind"]), ("Course", f["course"] or "General"), ("Shared by", f["owner"]),
             ("Uploaded", f["at"]), ("Size", human(f["size"])), ("File name", f["name"]))
    delete = delete_button(f["id"], f["title"], user["csrf"]) if file.can_delete(user, f["owner_id"]) else ""
    body = (f"<p class='crumb'><a href='/files'>Files</a> / {esc(f['kind'])}</p><h1 class='filename'>{esc(f['title'])}</h1>"
            + (f"<p>{esc(f['description'])}</p>" if f["description"] else "")
            + f"<div class='split'>{_viewer(f, file.open_type(f['name']))}<div class='card'><h2>Details</h2><dl>"
            + "".join(f"<dt>{k}</dt><dd>{esc(v)}</dd>" for k, v in facts)
            + f"</dl><div class='tools'><a class='btn main' href='/files/{f['id']}/download'>Download</a>{delete}</div></div></div>")
    req.page(user, f["title"], body)
