"""Minimal loopback-only UI. No uploaded code or user-provided paths."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
import json
import secrets
from threading import Lock

from winnilab import bundle
from .services import validate_config

ASSETS = {"/": ("index.html", "text/html"),
          "/lab.js": ("lab.js", "text/javascript"),
          "/lab.css": ("lab.css", "text/css")}


class Lab(ThreadingHTTPServer):
    """Local applications share the same session checks and bounded JSON transport."""

    package = __package__
    resources = ASSETS
    endpoint = "/api/run"

    @staticmethod
    def validate(config):
        if not isinstance(config, dict) or set(config) != {"service", "policy", "fault"}:
            raise ValueError("Choose a service, policy and fault")
        validate_config(**config)

    def __init__(self, execute, port=0):
        self.assets = {key: (files(self.package).joinpath(name).read_bytes(), mime)
                       for key, (name, mime) in self.resources.items()}
        png = files("winnilab.viewer").joinpath("winni.png").read_bytes()
        self.assets["/winni.png"] = (png, "image/png")
        self.execute = execute
        self.lock = Lock()
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.token = secrets.token_urlsafe(32)
        self.url = f"http://{self.host}/#{self.token}"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, data=b"", mime="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", mime if mime == "image/png" else mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; frame-ancestors 'none'; object-src 'none'; "
                         "base-uri 'none'; form-action 'none'")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (ConnectionResetError, BrokenPipeError):
            pass

    def allowed(self, write=False):
        origin = self.headers.get_all("Origin")
        if (self.headers.get_all("Host") != [self.server.host]
                or self.headers.get("Sec-Fetch-Site") not in (None, "none", "same-origin")
                or (origin != ["http://" + self.server.host] and (write or origin is not None))):
            return False
        if not write:
            return True
        tokens = self.headers.get_all("X-Winnilab-Token", [])
        return (len(tokens) == 1 and tokens[0].isascii()
                and secrets.compare_digest(tokens[0], self.server.token))

    def do_GET(self):
        if not self.allowed():
            return self.reply(403)
        if self.path not in self.server.assets:
            return self.reply(404)
        return self.reply(200, *self.server.assets[self.path])

    def do_POST(self):
        if not self.allowed(write=True):
            return self.reply(403, b'{"error":"Session expired. Reopen the full local URL."}')
        if self.path != self.server.endpoint:
            return self.reply(404)
        lengths = self.headers.get_all("Content-Length", [])
        if (self.headers.get("Transfer-Encoding") or len(lengths) != 1 or len(lengths[0]) > 4
                or not lengths[0].isascii() or not lengths[0].isdecimal() or int(lengths[0]) > 512
                or self.headers.get_content_type() != "application/json"):
            return self.reply(400)
        self.connection.settimeout(10)
        try:
            raw = self.rfile.read(int(lengths[0]))
            if len(raw) != int(lengths[0]):
                return self.reply(400)
            config = bundle.decode(raw)
            self.server.validate(config)
        except ValueError as exc:
            return self.reply(400, json.dumps({"error": str(exc)[:180]}).encode())
        try:
            with self.server.lock:
                result = self.server.execute(**config)
            return self.reply(200, bundle.canonical(result))
        except Exception:
            return self.reply(500, b'{"error":"Run stopped. Check the installed lab and retry."}')


def serve(execute, port):
    with Lab(execute, port) as server:
        print(server.url, flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
