"""Vercel Python serverless function: convert an uploaded document to Markdown.

The frontend POSTs the raw file bytes as the request body and passes the original
filename in the `x-filename` header (URL-encoded). We write the bytes to /tmp with
the correct extension so MarkItDown's type detection works, convert, and return JSON.
"""

import json
import os
import tempfile
from http.server import BaseHTTPRequestHandler
from urllib.parse import unquote

# Vercel caps request bodies at ~4.5 MB; guard a little above that with a clear error.
MAX_BYTES = 8 * 1024 * 1024

# Formats supported by the installed extras (see requirements.txt). Files with no
# extension are allowed through so MarkItDown/magika can sniff the content.
ALLOWED_EXTS = {
    ".pdf", ".docx", ".pptx", ".xlsx", ".xls", ".csv", ".json", ".xml",
    ".html", ".htm", ".txt", ".md", ".markdown", ".zip", ".epub", ".msg",
}


def _convert(body: bytes, filename: str) -> str:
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
    def _json(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._json(200, {"status": "ok", "message": "POST a file to convert it to Markdown."})

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
        except (TypeError, ValueError):
            length = 0

        if length <= 0:
            return self._json(400, {"error": "Empty request body — attach a file."})
        if length > MAX_BYTES:
            return self._json(413, {
                "error": "File too large. The limit is ~4.5 MB on Vercel's request body.",
            })

        filename = unquote(self.headers.get("x-filename", "upload"))
        ext = os.path.splitext(filename)[1].lower()
        if ext and ext not in ALLOWED_EXTS:
            return self._json(415, {
                "error": f"Unsupported file type: {ext}. See the README for supported formats.",
            })

        body = self.rfile.read(length)
        try:
            markdown = _convert(body, filename)
        except Exception as exc:  # surface the failure to the UI rather than a 500 page
            return self._json(500, {"error": f"Conversion failed: {exc}"})

        return self._json(200, {"filename": filename, "markdown": markdown})
