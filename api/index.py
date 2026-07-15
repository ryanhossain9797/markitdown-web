"""Vercel Python entrypoint for the MarkItDown web app.

Vercel treats `api/index.py` as the application entrypoint and routes ALL
requests here, so this single function does double duty:
  - GET  -> serve the index.html UI
  - POST -> convert the uploaded file to Markdown and return JSON
"""

import json
import os
import tempfile
from http.server import BaseHTTPRequestHandler
from urllib.parse import unquote

# Vercel caps request bodies at ~4.5 MB; guard a little above with a clear error.
MAX_BYTES = 8 * 1024 * 1024

ALLOWED_EXTS = {
    ".pdf", ".docx", ".pptx", ".xlsx", ".xls", ".csv", ".json", ".xml",
    ".html", ".htm", ".txt", ".md", ".markdown", ".zip", ".epub", ".msg",
}


def _load_html():
    """Read index.html from the project root (api/ is one level down)."""
    here = os.path.dirname(os.path.abspath(__file__))
    for path in (
        os.path.join(here, "..", "index.html"),
        os.path.join(os.getcwd(), "index.html"),
        "index.html",
    ):
        try:
            with open(path, "rb") as f:
                return f.read()
        except OSError:
            continue
    return None


def _convert(body, filename):
    # Imported lazily so cold-start import cost is only paid on POST, not GET.
    from markitdown import MarkItDown

    suffix = os.path.splitext(filename)[1].lower()
    md = MarkItDown()
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(body)
        tmp_path = tmp.name
    try:
        result = md.convert(tmp_path)
        return result.text_content or ""
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


class handler(BaseHTTPRequestHandler):
    def _send(self, status, content_type, body_bytes):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body_bytes)))
        self.end_headers()
        self.wfile.write(body_bytes)

    def _json(self, status, payload):
        self._send(status, "application/json; charset=utf-8",
                   json.dumps(payload).encode("utf-8"))

    def do_GET(self):
        html = _load_html()
        if html is None:
            return self._json(200, {
                "status": "ok",
                "message": "POST a file to convert it to Markdown.",
            })
        return self._send(200, "text/html; charset=utf-8", html)

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
        except (TypeError, ValueError):
            length = 0
        if length <= 0:
            return self._json(400, {"error": "Empty request body — attach a file."})
        if length > MAX_BYTES:
            return self._json(413, {"error": "File too large — the limit is ~4.5 MB on Vercel."})

        filename = unquote(self.headers.get("x-filename", "upload"))
        ext = os.path.splitext(filename)[1].lower()
        if ext and ext not in ALLOWED_EXTS:
            return self._json(415, {"error": f"Unsupported file type: {ext}"})

        body = self.rfile.read(length)
        try:
            markdown = _convert(body, filename)
        except Exception as exc:  # surface failures to the UI instead of a 500 page
            return self._json(500, {"error": f"Conversion failed: {exc}"})
        return self._json(200, {"filename": filename, "markdown": markdown})
