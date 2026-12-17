"""Read-only loopback viewer for validated v1 histories."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
import json
import re
import secrets

from ..bundle import compatible, validate_bundle

PAGE = 100
ASSETS = {
    "/": ("index.html", "text/html"),
    "/viewer.css": ("viewer.css", "text/css"),
    "/viewer.js": ("viewer.js", "text/javascript"),
}


def snapshot(bundle, neutral=False):
    """Static variant for offline demos. The HTTP endpoint only sends one page."""
    validate_bundle(bundle)
    scenario = bundle["scenario"]
    events = bundle["events"]
    markers = []
    quotes = []
    state = bundle["initial_state"].copy()
    for event in events:
        state.update(event["changes"])
        op = event["operation"]
        day = event["at_ms"] // 86_400_000 + 1
        if op == "quote" and type(rate := event["output"].get("rate_cents")) is int:
            quotes.append([day, rate, event["id"]])
        if op in ("watch.create", "watch.sync", "commit"):
            markers.append([day, op, event["id"]])
    return {
        "label": None if neutral else bundle["label"],
        "reason": None if neutral else bundle["checks"]["reason"],
        "status": bundle["checks"]["status"],
        "compatible": compatible(bundle),
        "scenario": scenario["id"],
        "request": scenario["request"],
        "held": len(state["rooms"]),
        "saved": int(state["receipt"] is not None),
        "quotes": quotes,
        "markers": markers,
        "count": len(events),
        "pageSize": PAGE,
        "events": events,
        "before": bundle["initial_state"],
    }


class Viewer(ThreadingHTTPServer):
    def __init__(self, data, port):
        self.assets = {
            path: (files(__package__).joinpath(name).read_bytes(), mime)
            for path, (name, mime) in ASSETS.items()
        }
        self.events = data.pop("events")
        state = data.pop("before").copy()
        self.meta = data
        self.starts = []
        # A shallow copy shares immutable ledger entries between page boundaries.
        for index, row in enumerate(self.events):
            if index % PAGE == 0:
                self.starts.append(state.copy())
            state.update(row["changes"])
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.token = secrets.token_urlsafe(32)
        self.url = f"http://{self.host}/#{self.token}"

    def page(self, event_id):
        page = (event_id - 1) // PAGE
        start = page * PAGE
        return {
            **self.meta,
            "start": start,
            "events": self.events[start:start + PAGE],
            "before": self.starts[page],
        }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Never log URLs, request headers or data.

    def reply(self, status, body=b"", mime="text/plain"):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; frame-ancestors 'none'; "
                         "base-uri 'none'; object-src 'none'; form-action 'none'")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass  # Superseded navigation.

    def do_GET(self):
        server = self.server
        if (self.headers.get_all("Host") != [server.host]
                or self.headers.get_all("Origin") not in (None, ["http://" + server.host])
                or self.headers.get("Sec-Fetch-Site") not in (None, "none", "same-origin")):
            return self.reply(403)
        if self.path in server.assets:
            return self.reply(200, *server.assets[self.path])
        match = re.fullmatch(r"/api/runs/current(?:\?event=([1-9][0-9]{0,4}))?", self.path)
        if not match:
            return self.reply(404)
        tokens = self.headers.get_all("X-Winnilab-Token", [])
        if (len(tokens) != 1 or not tokens[0].isascii()
                or not secrets.compare_digest(tokens[0], server.token)):
            return self.reply(403)
        event_id = int(match[1] or len(server.events))
        if event_id > len(server.events):
            return self.reply(404)
        body = json.dumps(server.page(event_id), ensure_ascii=False).encode()
        self.reply(200, body, "application/json")


def create_server(bundle, neutral=False, port=0):
    return Viewer(snapshot(bundle, neutral), port)


def serve(bundle, neutral=False, port=0):
    with create_server(bundle, neutral, port) as server:
        print(server.url, flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
