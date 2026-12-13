"""entities/file: uploaded files and the rules for who may see or delete them."""


def can_view(user, owner_id, owner_role):
    """Admin sees all; everyone sees their own files and staff course materials; staff see student work."""
    return (user["role"] == "admin" or user["id"] == owner_id or owner_role == "staff"
            or (user["role"] == "staff" and owner_role == "student"))


def can_delete(user, owner_id):
    """Only the owner or an admin may delete a file."""
    return user["role"] == "admin" or user["id"] == owner_id


def list_visible(conn, user):
    rows = conn.execute(
        "SELECT f.id, f.name, f.size, to_char(f.created_at, 'YYYY-MM-DD HH24:MI'), o.id, o.username, o.role, "
        "COALESCE(b.username, '-') FROM files f JOIN users o ON o.id = f.owner_id "
        "LEFT JOIN users b ON b.id = f.uploaded_by ORDER BY f.created_at DESC").fetchall()
    return [r for r in rows if can_view(user, r[4], r[6])]


def get(conn, file_id):
    """(name, stored, size, owner_id, owner_role, owner_username) or None."""
    return conn.execute("SELECT f.name, f.stored, f.size, f.owner_id, o.role, o.username FROM files f "
                        "JOIN users o ON o.id = f.owner_id WHERE f.id = %s", (file_id,)).fetchone()


def used_bytes(conn, owner_id):
    return conn.execute("SELECT COALESCE(sum(size), 0) FROM files WHERE owner_id = %s", (owner_id,)).fetchone()[0]


def create(conn, owner_id, uploaded_by, name, stored, size):
    conn.execute("INSERT INTO files (owner_id, uploaded_by, name, stored, size) VALUES (%s, %s, %s, %s, %s)",
                 (owner_id, uploaded_by, name, stored, size))


def delete(conn, file_id):
    conn.execute("DELETE FROM files WHERE id = %s", (file_id,))


def stored_names_of(conn, owner_id):
    return [r[0] for r in conn.execute("SELECT stored FROM files WHERE owner_id = %s", (owner_id,)).fetchall()]
