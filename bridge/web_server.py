"""Zero-dependency HTTP + Server-Sent Events (SSE) server for the L2 Elevator HMI Dashboard."""

from __future__ import annotations

import json
import os
import queue
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

from bridge.engine import CoSimEngine

WEB_DIR = os.path.join(os.path.dirname(__file__), "web")

_MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".json": "application/json; charset=utf-8",
    ".ico": "image/x-icon",
}


class _ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def create_web_server(
    engine: CoSimEngine,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
) -> _ReusableThreadingHTTPServer:
    """Create a ThreadingHTTPServer wired to CoSimEngine."""

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            # Silence noisy per-request access logs in terminal
            return

        def _send_json(self, data: dict[str, Any], status: int = HTTPStatus.OK) -> None:
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json_body(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or "0")
            raw = self.rfile.read(length) if length > 0 else b"{}"
            return json.loads(raw.decode("utf-8"))

        def _serve_static(self, rel_path: str) -> None:
            safe_rel = os.path.normpath(rel_path.lstrip("/"))
            if safe_rel.startswith("..") or os.path.isabs(safe_rel):
                self.send_error(HTTPStatus.FORBIDDEN)
                return
            full_path = os.path.join(WEB_DIR, safe_rel)
            if not os.path.isfile(full_path):
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            ext = os.path.splitext(full_path)[1].lower()
            mime = _MIME_TYPES.get(ext, "application/octet-stream")
            with open(full_path, "rb") as fh:
                content = fh.read()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(content)

        def _handle_sse(self) -> None:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.end_headers()

            q = engine.subscribe_sse()
            try:
                # Send initial state immediately
                init_payload = json.dumps(engine.get_state_payload(), ensure_ascii=False)
                self.wfile.write(f"data: {init_payload}\n\n".encode("utf-8"))
                self.wfile.flush()

                while True:
                    try:
                        item = q.get(timeout=4.0)
                        msg = json.dumps(item, ensure_ascii=False)
                        self.wfile.write(f"data: {msg}\n\n".encode("utf-8"))
                    except queue.Empty:
                        self.wfile.write(b": keepalive\n\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                pass
            finally:
                engine.unsubscribe_sse(q)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path
            if path == "/api/state":
                self._send_json(engine.get_state_payload())
            elif path == "/api/events":
                self._handle_sse()
            elif path in ("/", "/index.html"):
                self._serve_static("index.html")
            else:
                self._serve_static(path)

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path
            try:
                body = self._read_json_body()
                if path == "/api/cmd/call":
                    engine.pulse_call(
                        str(body["kind"]),
                        int(body["floor"]),
                        float(body.get("duration_ms", 220)) / 1000.0,
                    )
                    self._send_json({"ok": True})
                elif path == "/api/cmd/pulse":
                    engine.pulse_button(
                        str(body["name"]),
                        float(body.get("duration_ms", 250)) / 1000.0,
                    )
                    self._send_json({"ok": True})
                elif path == "/api/cmd/toggle":
                    engine.set_toggle(str(body["name"]), bool(body["value"]))
                    self._send_json({"ok": True})
                elif path == "/api/cmd/jog":
                    engine.set_jog(str(body["direction"]), bool(body["active"]))
                    self._send_json({"ok": True})
                elif path == "/api/cmd/scale":
                    applied = engine.set_time_scale(float(body["scale"]))
                    self._send_json({"ok": True, "scale": applied})
                elif path == "/api/cmd/overtravel":
                    engine.inject_overtravel(str(body["mode"]))
                    self._send_json({"ok": True})
                elif path == "/api/sw/config":
                    sw = engine.set_sw_config(
                        ropes_enabled=body.get("ropes_enabled"),
                        paused=body.get("paused"),
                    )
                    self._send_json({"ok": True, "sw": sw})
                else:
                    self._send_json({"ok": False, "error": f"Unknown endpoint: {path}"}, HTTPStatus.NOT_FOUND)
            except (KeyError, ValueError, TypeError, json.JSONDecodeError) as exc:
                self._send_json({"ok": False, "error": str(exc)}, HTTPStatus.BAD_REQUEST)
            except Exception as exc:  # noqa: BLE001
                self._send_json({"ok": False, "error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)

    return _ReusableThreadingHTTPServer((host, port), Handler)


def start_web_server_background(
    engine: CoSimEngine,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
) -> tuple[_ReusableThreadingHTTPServer, threading.Thread]:
    server = create_web_server(engine, host=host, port=port)
    thread = threading.Thread(target=server.serve_forever, name="WebHMI-HTTP", daemon=True)
    thread.start()
    return server, thread
