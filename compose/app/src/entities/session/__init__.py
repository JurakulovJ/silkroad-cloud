"""entities/session: login sessions, stored by token hash."""
from shared.config import SESSION_SECONDS
from shared.security import new_token, token_hash

FIELDS = ("id", "username", "role", "requested_role", "csrf", "token_hash")


def create(conn, user_id):
    """Start a session; returns the raw token for the cookie."""
    token = new_token(32)
    conn.execute("DELETE FROM sessions WHERE expires_at < now()")
    conn.execute("INSERT INTO sessions (token_hash, user_id, csrf, expires_at) VALUES "
                 "(%s, %s, %s, now() + make_interval(secs => %s))",
                 (token_hash(token), user_id, new_token(24), SESSION_SECONDS))
    return token


def find_user(conn, token):
    """The signed-in user for a cookie token, or None if expired, unknown or disabled."""
    row = conn.execute(
        "SELECT u.id, u.username, u.role, u.requested_role, s.csrf, s.token_hash FROM sessions s "
        "JOIN users u ON u.id = s.user_id WHERE s.token_hash = %s AND s.expires_at > now() "
        "AND NOT u.disabled", (token_hash(token),)).fetchone()
    return dict(zip(FIELDS, row)) if row else None


def end(conn, hashed):
    conn.execute("DELETE FROM sessions WHERE token_hash = %s", (hashed,))


def end_all_for(conn, user_id):
    conn.execute("DELETE FROM sessions WHERE user_id = %s", (user_id,))
