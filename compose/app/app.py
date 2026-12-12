"""Silk Road Academy portal: a minimal web app that reads from PostgreSQL.
GET /        HTML page: courses from the DB + number of media assets (503 if the DB is down)
GET /health  JSON: proves app -> db connectivity (HTTP 200 ok / 503 degraded)
"""
import html
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg

MEDIA_DIR = os.environ.get("MEDIA_DIR", "/media")


def connect():
    with open(os.environ["DB_PASSWORD_FILE"]) as f:
        password = f.read().strip()
    return psycopg.connect(
        host=os.environ.get("DB_HOST", "db"),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=password,
        connect_timeout=3,
    )


def media_count():
    try:
        return len([n for n in os.listdir(MEDIA_DIR) if not n.startswith(".")])
    except OSError:
        return -1


class Handler(BaseHTTPRequestHandler):
    server_version = "portal"
    sys_version = ""

    def _send(self, code, body, ctype):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/health":
            try:
                with connect() as conn:
                    n = conn.execute("SELECT count(*) FROM courses").fetchone()[0]
                self._send(200, json.dumps({"status": "ok", "db": "ok", "courses": n,
                                            "media_assets": media_count()}), "application/json")
            except Exception as exc:  # report the failure class only, never details
                self._send(503, json.dumps({"status": "degraded",
                                            "db": "error: " + type(exc).__name__}), "application/json")
            return
        if path == "/":
            code = 200
            try:
                with connect() as conn:
                    rows = conn.execute("SELECT code, title FROM courses ORDER BY code").fetchall()
                items = "".join(f"<li>{html.escape(c)} - {html.escape(t)}</li>" for c, t in rows)
                status = f"{len(rows)} courses loaded from PostgreSQL"
            except Exception as exc:
                code, items, status = 503, "", "Database unavailable (" + type(exc).__name__ + ")"
            page = (
                "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
                "<title>Silk Road Academy Portal</title></head><body>"
                "<h1>Silk Road Academy of Digital Arts</h1>"
                f"<p>{html.escape(status)} | media assets: {media_count()}</p>"
                f"<ul>{items}</ul></body></html>"
            )
            self._send(code, page, "text/html; charset=utf-8")
            return
        self._send(404, "not found", "text/plain")

    do_HEAD = do_GET  # same headers, no body (used by curl -I and monitoring)

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args), flush=True)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
