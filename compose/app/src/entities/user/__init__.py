"""entities/user: accounts, roles, lockout state."""
from shared.config import LOCK_MINUTES
from shared.db import UniqueViolation


def find_for_login(conn, username):
    """(id, password_hash, disabled, locked_now, minutes_left) or None."""
    return conn.execute("SELECT id, password_hash, disabled, locked_until > now(), "
                        "ceil(extract(epoch FROM locked_until - now()) / 60) FROM users WHERE username = %s",
                        (username,)).fetchone()


def register(conn, username, password_hash, requested_role=None):
    """New accounts always start as student; returns the id, or None if the name is taken."""
    try:
        return conn.execute("INSERT INTO users (username, password_hash, role, requested_role) VALUES "
                            "(%s, %s, 'student', %s) RETURNING id",
                            (username, password_hash, requested_role)).fetchone()[0]
    except UniqueViolation:
        return None


def create_first_admin(conn, password_hash):
    """Returns True if the 'admin' account was created now."""
    cur = conn.execute("INSERT INTO users (username, password_hash, role) VALUES ('admin', %s, 'admin') "
                       "ON CONFLICT (username) DO NOTHING", (password_hash,))
    return bool(cur.rowcount)


def record_failed_login(conn, user_id):
    return conn.execute("UPDATE users SET failed_logins = failed_logins + 1 WHERE id = %s RETURNING failed_logins",
                        (user_id,)).fetchone()[0]


def lock(conn, user_id):
    conn.execute("UPDATE users SET failed_logins = 0, locked_until = now() + make_interval(mins => %s) "
                 "WHERE id = %s", (LOCK_MINUTES, user_id))


def clear_lock(conn, user_id):
    conn.execute("UPDATE users SET failed_logins = 0, locked_until = NULL WHERE id = %s", (user_id,))


def get(conn, user_id):
    """(username, role) or None."""
    return conn.execute("SELECT username, role FROM users WHERE id = %s", (user_id,)).fetchone()


def get_active(conn, user_id):
    """(id, role) of an enabled account, or None."""
    return conn.execute("SELECT id, role FROM users WHERE id = %s AND NOT disabled", (user_id,)).fetchone()


def list_with_usage(conn):
    """(id, username, role, requested_role, disabled, locked, created, file_count, bytes) per user."""
    return conn.execute(
        "SELECT u.id, u.username, u.role, u.requested_role, u.disabled, u.locked_until > now(), "
        "to_char(u.created_at, 'YYYY-MM-DD'), count(f.id), COALESCE(sum(f.size), 0) FROM users u "
        "LEFT JOIN files f ON f.owner_id = u.id GROUP BY u.id ORDER BY u.role, u.username").fetchall()


def approve_staff(conn, user_id):
    conn.execute("UPDATE users SET role = 'staff', requested_role = NULL WHERE id = %s", (user_id,))


def reject_staff(conn, user_id):
    conn.execute("UPDATE users SET requested_role = NULL WHERE id = %s", (user_id,))


def set_role(conn, user_id, role):
    conn.execute("UPDATE users SET role = %s, requested_role = NULL WHERE id = %s", (role, user_id))


def set_disabled(conn, user_id, disabled):
    conn.execute("UPDATE users SET disabled = %s WHERE id = %s", (disabled, user_id))


def delete(conn, user_id):
    conn.execute("DELETE FROM users WHERE id = %s", (user_id,))
