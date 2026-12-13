"""shared/http: request/response plumbing shared by every route."""
import json
import os
import shutil
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, quote

from shared.config import MB


class BaseHandler(BaseHTTPRequestHandler):
    server_version = "portal"
    sys_version = ""
    protocol_version = "HTTP/1.1"

    def client_ip(self):
        return self.headers.get("X-Real-IP") or self.client_address[0]

    def send(self, code, body, ctype="text/html; charset=utf-8", headers=()):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_attachment(self, path, name):
        """Always a download, never rendered: uploaded HTML/SVG cannot run in the portal's origin."""
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(os.path.getsize(path)))
        self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(name)}")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            with open(path, "rb") as fh:
                shutil.copyfileobj(fh, self.wfile, MB)

    def redirect(self, location, headers=()):
        self.send(303, "", headers=[("Location", location), *headers])

    def json_reply(self, code, message, **extra):
        self.send(code, json.dumps({"message": message, **extra}), "application/json")

    def form(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 65536:
            self.close_connection = True
            return None
        return {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode(errors="replace")).items()}

    def cookie(self, name):
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == name:
                return v
        return None

    def flash_from_query(self):
        q = parse_qs(self.path.partition("?")[2])
        if "ok" in q:
            return ("ok", q["ok"][0][:200])
        if "err" in q:
            return ("err", q["err"][0][:200])
        return None

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.client_ip(), fmt % args), flush=True)
