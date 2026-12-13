"""entities/audit: the audit log table."""


def record(conn, actor, ip, action, detail=""):
    conn.execute("INSERT INTO audit_log (actor, ip, action, detail) VALUES (%s, %s, %s, %s)",
                 (actor, ip, action, detail[:500]))


def latest(conn, limit=60):
    return conn.execute("SELECT to_char(at, 'MM-DD HH24:MI:SS'), COALESCE(actor, '-'), COALESCE(ip, '-'), action, "
                        "COALESCE(detail, '') FROM audit_log ORDER BY id DESC LIMIT %s", (limit,)).fetchall()
