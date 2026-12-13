"""features/download_file: permission-checked downloads, always as attachments."""
import os

from entities import audit, file
from shared.lib import upload_path


def handle(req, conn, current, file_id):
    row = file.get(conn, file_id)
    if not row or not file.can_view(current, row[3], row[4]):
        return req.page(current, "Not found", "<h1>File not found</h1>", 404)
    name, stored = row[0], row[1]
    path = upload_path(stored)
    if not os.path.exists(path):
        return req.page(current, "Missing", "<h1>File missing on disk</h1><p>Restore it from a backup.</p>", 410)
    audit.record(conn, current["username"], req.client_ip(), "download", name)
    req.send_attachment(path, name)
