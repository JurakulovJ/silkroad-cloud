"""shared/http: request/response plumbing shared by every route."""
import json
import os
import re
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

    def send_file(self, path, name, ctype=None):
        """A download, unless ctype (from the OPEN_TYPES allow-list) says the browser may show it.
        Uploaded HTML/SVG is never shown, so it cannot run in the portal's origin.
        Range requests are answered because video players need them to seek."""
        size = os.path.getsize(path)
        start, end, code = 0, size - 1, 200
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        if m and (m[1] or m[2]):
            if m[1]:
                start, end = int(m[1]), min(int(m[2] or size - 1), size - 1)
            else:
                start = max(0, size - int(m[2]))
            if start > end:
                return self.send(416, "", headers=[("Content-Range", f"bytes */{size}")])
            code = 206
        self.send_response(code)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Accept-Ranges", "bytes")
        if code == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Disposition", f"{'inline' if ctype else 'attachment'}; filename*=UTF-8''{quote(name)}")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command == "HEAD":
            return
        remaining = end - start + 1
        try:
            with open(path, "rb") as fh:
                fh.seek(start)
                while remaining and (chunk := fh.read(min(remaining, MB))):
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        except ConnectionError:                  # the browser stopped the download or skipped in a video
            self.close_connection = True

    def query(self):
        return {k: v[0] for k, v in parse_qs(self.path.partition("?")[2]).items()}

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
