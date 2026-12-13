"""entities/file: uploaded files and the rules for who may see or delete them."""
from shared.config import OPEN_TYPES
from shared.lib import extension

FIELDS = ("id", "name", "stored", "size", "title", "kind", "course", "description", "at",
          "owner_id", "owner", "owner_role", "uploaded_by")
_SELECT = ("SELECT f.id, f.name, f.stored, f.size, COALESCE(NULLIF(f.title, ''), f.name), f.kind, f.course, f.description, "
           "to_char(f.created_at, 'YYYY-MM-DD HH24:MI'), o.id, o.username, o.role, COALESCE(b.username, '-') "
           "FROM files f JOIN users o ON o.id = f.owner_id LEFT JOIN users b ON b.id = f.uploaded_by ")


def can_view(user, owner_id, owner_role):
    """Admin sees all; everyone sees their own files and staff course materials; staff see student work."""
    return (user["role"] == "admin" or user["id"] == owner_id or owner_role == "staff"
            or (user["role"] == "staff" and owner_role == "student"))


def can_delete(user, owner_id):
    """Only the owner or an admin may delete a file."""
    return user["role"] == "admin" or user["id"] == owner_id


def open_type(name):
    """Content type for showing the file in the browser, or None if it can only be downloaded."""
    return OPEN_TYPES.get(extension(name))


def list_visible(conn, user):
    """Newest first, one dict per file (see FIELDS)."""
    rows = (dict(zip(FIELDS, r)) for r in conn.execute(_SELECT + "ORDER BY f.created_at DESC, f.id DESC").fetchall())
    return [f for f in rows if can_view(user, f["owner_id"], f["owner_role"])]


def get_visible(conn, user, file_id):
    """The file as a dict, or None if it does not exist or this user may not see it."""
    row = conn.execute(_SELECT + "WHERE f.id = %s", (file_id,)).fetchone()
    f = dict(zip(FIELDS, row)) if row else None
    return f if f and can_view(user, f["owner_id"], f["owner_role"]) else None


def used_bytes(conn, owner_id):
    return conn.execute("SELECT COALESCE(sum(size), 0) FROM files WHERE owner_id = %s", (owner_id,)).fetchone()[0]


def create(conn, owner_id, uploaded_by, name, stored, size, title="", kind="Other", course="", description=""):
    conn.execute("INSERT INTO files (owner_id, uploaded_by, name, stored, size, title, kind, course, description) "
                 "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                 (owner_id, uploaded_by, name, stored, size, title, kind, course, description))


def delete(conn, file_id):
    conn.execute("DELETE FROM files WHERE id = %s", (file_id,))


def stored_names_of(conn, owner_id):
    return [r[0] for r in conn.execute("SELECT stored FROM files WHERE owner_id = %s", (owner_id,)).fetchall()]
