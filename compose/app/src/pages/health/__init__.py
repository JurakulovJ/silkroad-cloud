"""pages/health: JSON for monitoring - proves app -> db connectivity (200 ok / 503 degraded)."""
import json

from entities import course
from shared.db import connect
from shared.lib import media_count


def render(req):
    try:
        with connect() as conn:
            n = course.count(conn)
        req.send(200, json.dumps({"status": "ok", "db": "ok", "courses": n, "media_assets": media_count()}),
                 "application/json")
    except Exception as exc:  # report the failure class only, never details (pool timeouts too)
        req.send(503, json.dumps({"status": "degraded", "db": "error: " + type(exc).__name__}), "application/json")
