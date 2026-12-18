"""Loopback-only UI for two preselected, trusted Agent Connect configurations."""
from http.server import BaseHTTPRequestHandler
import json
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory
from pathlib import Path

from winnilab import bundle

from .service import OPERATIONS, _Loopback
from .studio import render


def execute(base, candidate, request):
    if (type(request) is not dict or set(request) != {"fault", "after"}
            or type(request["after"]) is not int or request["after"] not in (1, 2)
            or request["fault"] not in ("normal", *OPERATIONS)):
        raise ValueError("Select a supported condition and checkpoint.")
    kind = request["fault"]
    fault = None if kind == "normal" else dict(kind=kind, operation=OPERATIONS[kind], attempt=1)
    if kind == "delayed_reply":
        fault["delay_ms"] = 150
    # Isolate global state between browser actions. Only CLI-selected configs
    # supply entry points, tools and application parameters. No shell involved.
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, config in (("base", base), ("fixed", candidate)):
            (root / name).write_text(json.dumps(dict(config, fault=fault)), encoding="utf-8")
        output = root / "comparison.json"
        result = subprocess.run(
            [sys.executable, "-m", "bring.studio", "run", root / "base", root / "fixed",
             "-o", output, "--after", str(request["after"])],
            timeout=90, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
        if result.returncode:
            raise ValueError("Comparison stopped. Check the terminal for the first mismatch.")
        return bundle._read(output)


class Handler(BaseHTTPRequestHandler):
    timeout = 5

    def _send(self, status, body, mime="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'; "
                         "script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'self'")
        self.end_headers()
        self.wfile.write(body)

    def _valid_host(self):
        return self.headers.get_all("Host") == [self.server.host]

    def do_GET(self):
        if self.path != "/" or not self._valid_host():
            return self._send(404, b"{}")
        self._send(200, self.server.page, "text/html")

    def do_POST(self):
        if (self.path != "/run" or not self._valid_host()
                or self.headers.get_all("Origin") != ["http://" + self.server.host]
                or self.headers.get_all("X-Studio-Token") != [self.server.token]
                or len(self.headers.get_all("Content-Type", [])) != 1
                or self.headers.get_content_type() != "application/json"
                or "Transfer-Encoding" in self.headers):
            return self._send(403, b'{"error":"Open the local Studio URL again."}')
        sizes = self.headers.get_all("Content-Length", [])
        if (len(sizes) != 1 or not sizes[0].isascii() or not sizes[0].isdigit()
                or len(sizes[0]) > 3 or not 0 < int(sizes[0]) <= 256):
            return self._send(400, b'{"error":"Invalid request size."}')
        try:
            body = self.rfile.read(int(sizes[0]))
            if len(body) != int(sizes[0]):
                raise ValueError("Incomplete request.")
            request = bundle.decode(body)
            result = execute(*self.server.agents, request)
        except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
            return self._send(400, bundle.canonical({"error": str(exc)}))
        self._send(200, bundle.canonical(result))


def serve(base, candidate, port):
    if base["expected"] != candidate["expected"]:
        raise ValueError("Both configurations must have the same expected order.")
    with _Loopback(("127.0.0.1", port), Handler) as server:
        server.agents = base, candidate
        server.host = f"127.0.0.1:{server.server_port}"
        server.token = secrets.token_hex(32)
        server.page = render([], server.token, base["agent"]).encode()
        print(f"Open http://{server.host}/ · press Ctrl+C to stop", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0
