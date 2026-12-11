"""Small loopback-only server for the playground."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import check
from .config import jev_key
from .examples import EXAMPLES

WEB = Path(__file__).resolve().parents[1] / "web"
ASSETS = {
    "/": ("index.html", "text/html"),
    "/style.css": ("style.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
}


class Playground(BaseHTTPRequestHandler):
    def _send(self, data, mime="application/json", status=200):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'",
        )
        self.end_headers()
        self.wfile.write(data)

    def _local(self):
        host = self.headers.get("Host")
        port = self.server.server_port
        return (
            host in (f"127.0.0.1:{port}", f"localhost:{port}")
            and self.headers.get("Origin", f"http://{host}") == f"http://{host}"
        )

    def do_GET(self):
        if not self._local():
            return self._send({"error": "Use the local playground URL."}, status=403)
        if self.path == "/api/examples":
            return self._send({"examples": EXAMPLES, "jev_available": bool(jev_key())})
        if self.path in ASSETS:
            name, mime = ASSETS[self.path]
            return self._send((WEB / name).read_bytes(), mime)
        self._send({"error": "Unknown resource."}, status=404)

    def do_POST(self):
        if not self._local():
            return self._send({"error": "Use the local playground URL."}, status=403)
        if self.path != "/api/check":
            return self._send({"error": "Unknown resource."}, status=404)
        if self.headers.get_content_type() != "application/json":
            return self._send({"error": "Expected JSON."}, status=415)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 65536:
                return self._send({"error": "Enter a request of up to 64 KiB."}, status=413)
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise TypeError("Expected a JSON object.")
            result = check(
                data.get("reference"),
                data.get("answer"),
                data.get("required", []),
                data.get("engine", "offline"),
            )
        except (json.JSONDecodeError, UnicodeError, RecursionError):
            return self._send({"error": "Invalid JSON."}, status=400)
        except (TypeError, ValueError) as exc:
            return self._send({"error": str(exc)}, status=400)
        except RuntimeError as exc:
            return self._send({"error": str(exc)}, status=502)
        self._send(result)


def serve(port):
    with ThreadingHTTPServer(("127.0.0.1", port), Playground) as server:
        print(
            f"Grounded is running at http://127.0.0.1:{server.server_port}/  (Ctrl+C to stop)",
            flush=True,
        )
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
