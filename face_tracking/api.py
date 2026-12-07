"""Localhost JSON API for the tracker and standalone device emulator."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from math import isfinite


def server(port, tracker=None, mock=None):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, code, data):
            body = json.dumps(data, allow_nan=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

        def local(self):
            port = self.server.server_port
            return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

        def do_GET(self):
            if not self.local():
                self.reply(403, {"error": "localhost only"})
            elif tracker and self.path == "/v1/status":
                self.reply(200, tracker.snapshot())
            elif mock and self.path == "/api/status":
                self.reply(200, mock.status())
            else:
                self.reply(404, {"error": "unknown route"})

        def do_POST(self):
            if (not self.local() or self.headers.get("Origin")
                    or self.headers.get_content_type() != "application/json"
                    or (tracker and self.headers.get("X-Tracking-Control") != "1")):
                self.reply(403, {"error": "invalid control request"})
                return
            try:
                length = int(self.headers.get("Content-Length", "-1"))
                if not 0 < length <= 1024:
                    raise ValueError
                self.connection.settimeout(1)
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict):
                    raise ValueError
                if tracker and self.path == "/v1/tracking" and type(data.get("enabled")) is bool:
                    if data["enabled"]:
                        armed = tracker.arm()
                        self.reply(200 if armed else 409, tracker.snapshot())
                    else:
                        tracker.stop()
                        self.reply(200, tracker.snapshot())
                elif tracker and self.path == "/v1/stop":
                    tracker.stop()
                    self.reply(200, tracker.snapshot())
                elif mock and self.path == "/api/track":
                    angles = [data[key] for key in ("pan_deg", "tilt_deg")]
                    if any(type(a) not in (int, float) or not isfinite(a) or not 0 <= a <= 180 for a in angles):
                        raise ValueError
                    self.reply(200, mock.track(*angles))
                elif mock and self.path == "/api/stop":
                    self.reply(200, mock.stop())
                else:
                    self.reply(404, {"error": "unknown route"})
            except (ValueError, KeyError, OSError):
                self.reply(400, {"error": "invalid request"})

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
