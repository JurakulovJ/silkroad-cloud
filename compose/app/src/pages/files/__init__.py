"""pages/files: every file the user may see, in tabs, with search and filters."""
from urllib.parse import urlencode

from entities import course, file
from features.upload_file import upload_button, upload_dialog
from shared.config import KINDS
from shared.lib import esc
from widgets import file_table

TABS = {
    "all": ("All files", lambda user, f: True),
    "materials": ("Course materials", lambda user, f: f["owner_role"] == "staff"),
    "work": ("Student work", lambda user, f: f["owner_role"] == "student" and f["owner_id"] != user["id"]),
    "mine": ("My files", lambda user, f: f["owner_id"] == user["id"]),
}
RULES = {
    "student": "Open the materials your teachers share, and hand in your own work.",
    "staff": "Share course materials with every student, and open the work they hand in.",
    "admin": "You can see and delete every file. Use the Admin page to upload on behalf of a user.",
}


def _options(values, chosen, first):
    out = [f"<option value=''>{first}</option>"]
    out += [f"<option value='{esc(v)}'{' selected' if v == chosen else ''}>{esc(label)}</option>" for v, label in values]
    return "".join(out)


def render(req, conn, user):
    q = req.query()
    tab = q.get("tab") if q.get("tab") in TABS else "all"
    text, code, kind = q.get("q", "").strip()[:100], q.get("course", ""), q.get("kind", "")
    courses, visible = course.list_titles(conn), file.list_visible(conn, user)

    def wanted(f):
        return ((not code or f["course"] == code) and (not kind or f["kind"] == kind)
                and text.lower() in " ".join((f["title"], f["name"], f["description"], f["owner"])).lower())

    tabs = []
    for key, (label, belongs) in TABS.items():
        if key == "work" and user["role"] == "student":
            continue
        link = esc("/files?" + urlencode({k: v for k, v in (("tab", key), ("q", text), ("course", code), ("kind", kind)) if v}))
        count = sum(belongs(user, f) and wanted(f) for f in visible)
        tabs.append(f"<a href='{link}'{' aria-current=page' if key == tab else ''}>{label} <small>{count}</small></a>")
    rows = [f for f in visible if TABS[tab][1](user, f) and wanted(f)]
    filtered = text or code or kind
    kinds = [(k, k) for k in dict.fromkeys(KINDS["staff"][:-1] + KINDS["student"])]
    body = (f"<div class='top'><div><h1>Files</h1><p>{RULES[user['role']]}</p></div>{upload_button()}</div>"
            f"<nav class='tabs' aria-label='File groups'>{''.join(tabs)}</nav>"
            f"<form class='filters' method='get' action='/files'><input type='hidden' name='tab' value='{tab}'>"
            f"<input type='search' name='q' value='{esc(text)}' placeholder='Search title, file name or owner' aria-label='Search'>"
            f"<select name='course' aria-label='Course'>{_options([(c, c) for c, _ in courses], code, 'All courses')}</select>"
            f"<select name='kind' aria-label='Type'>{_options(kinds, kind, 'All types')}</select><button class='light'>Search</button>"
            f"{f'<a href=/files?tab={tab}>Clear</a>' if filtered else ''}</form>"
            + file_table.render(user, rows, "Nothing matches your search." if filtered else "No files here yet.")
            + upload_dialog(user, courses))
    req.page(user, "Files", body, flash=req.flash_from_query())
