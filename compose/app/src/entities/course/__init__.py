"""entities/course: the courses table."""


def list_titles(conn):
    return conn.execute("SELECT code, title FROM courses ORDER BY code").fetchall()


def list_all(conn):
    return conn.execute("SELECT id, code, title FROM courses ORDER BY code").fetchall()


def count(conn):
    return conn.execute("SELECT count(*) FROM courses").fetchone()[0]


def add(conn, code, title):
    conn.execute("INSERT INTO courses (code, title) VALUES (%s, %s)", (code, title))


def delete(conn, course_id):
    """Returns the deleted course code, or None."""
    row = conn.execute("DELETE FROM courses WHERE id = %s RETURNING code", (course_id,)).fetchone()
    return row[0] if row else None
