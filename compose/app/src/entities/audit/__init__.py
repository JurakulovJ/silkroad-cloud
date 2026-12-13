"""entities/audit: the audit log table."""


def record(conn, actor, ip, action, detail=""):
    conn.execute("INSERT INTO audit_log (actor, ip, action, detail) VALUES (%s, %s, %s, %s)",
                 (actor, ip, action, detail[:500]))


def record_once(conn, actor, ip, action, detail=""):
    """Like record, but skips a repeat within 5 minutes: a video player asks for one file many times."""
    if not conn.execute("SELECT 1 FROM audit_log WHERE actor = %s AND action = %s AND detail = %s "
                        "AND at > now() - interval '5 minutes' LIMIT 1", (actor, action, detail[:500])).fetchone():
        record(conn, actor, ip, action, detail)


def latest(conn, limit=60):
    return conn.execute("SELECT to_char(at, 'MM-DD HH24:MI:SS'), COALESCE(actor, '-'), COALESCE(ip, '-'), action, "
                        "COALESCE(detail, '') FROM audit_log ORDER BY id DESC LIMIT %s", (limit,)).fetchall()
