"""Loopback viewer with session-local, immutable runs."""
from base64 import b64encode
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
import json
import re
import secrets

from threading import Lock

from .. import booking, bundle
from ..bundle import compatible, validate_bundle
from ..comparison import compare

PAGE = 100
ASSETS = {
    "/": ("index.html", "text/html"),
    "/winni.png": ("winni.png", "image/png"),
    "/viewer.css": ("viewer.css", "text/css"),
    "/viewer.js": ("viewer.js", "text/javascript"),
}


def embed_logo(template):
    """Inline the same local image in the header and favicon of a standalone demo."""
    png = files(__package__).joinpath("winni.png").read_bytes()
    uri = "data:image/png;base64," + b64encode(png).decode("ascii")
    if template.count('"/winni.png"') != 2:
        raise ValueError("Expected the Winni header and favicon in the template")
    return template.replace('"/winni.png"', f'"{uri}"')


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
    extra = {}
    if bundle["version"] == 2:
        checkpoint = bundle["checkpoint"]
        extra = {
            "digest": bundle["integrity_digest"],
            "checkpoint": {k: checkpoint[k] for k in ("id", "event")},
            "policy": bundle["scenario"]["policy"], "lineage": bundle["lineage"],
            "canFork": compatible(bundle) and not neutral and bundle["lineage"] is None,
            "synthetic": bundle["recordings"][0]["source"] == "synthetic",
        }
    return {
        **extra,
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


class Timeline:
    def __init__(self, run, neutral=False):
        self.run = run
        data = snapshot(run, neutral)
        self.events = data.pop("events")
        state = data.pop("before").copy()
        self.meta = data
        self.starts = []
        # A shallow copy shares immutable ledger entries between page boundaries.
        for index, row in enumerate(self.events):
            if index % PAGE == 0:
                self.starts.append(state.copy())
            state.update(row["changes"])

    def page(self, event_id):
        page = (event_id - 1) // PAGE
        start = page * PAGE
        return {
            **self.meta,
            "start": start,
            "events": self.events[start:start + PAGE],
            "before": self.starts[page],
        }


class Viewer(ThreadingHTTPServer):
    def __init__(self, run, neutral, port):
        self.runs = {"current": Timeline(run, neutral)}
        self.lock = Lock()
        self.assets = {
            path: (files(__package__).joinpath(name).read_bytes(), mime)
            for path, (name, mime) in ASSETS.items()
        }
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.token = secrets.token_urlsafe(32)
        self.url = f"http://{self.host}/#{self.token}"

    def fork(self, request):
        current = self.runs["current"]
        if not current.meta.get("canFork"):
            raise bundle.ContractError("Open a compatible parent with a checkpoint.")
        if not isinstance(request, dict) or request.keys() != {"policy", "parent_digest", "checkpoint_id"}:
            raise bundle.ContractError("Expected policy, parent_digest and checkpoint_id")
        policy = request["policy"]
        if policy not in ("local", "shared"):
            raise bundle.ContractError("Unknown policy")
        if request["parent_digest"] != current.meta["digest"]:
            raise bundle.ContractError("Stale parent digest. Reopen this run.")
        if request["checkpoint_id"] != current.meta["checkpoint"]["id"]:
            raise bundle.ContractError("Unknown checkpoint")
        # One parent and one checkpoint per session. Publish only complete children.
        with self.lock:
            if policy not in self.runs:
                child = booking.fork(current.run, policy)
                self.runs[policy] = Timeline(child)
        return policy


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Never log URLs, request headers or data.

    def reply(self, status, body=b"", mime="text/plain"):
        self.send_response(status)
        self.send_header("Content-Type", mime if mime == "image/png" else mime + "; charset=utf-8")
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

    def allowed(self, *, write=False, asset=False):
        headers = self.headers
        origin = headers.get_all("Origin")
        if (headers.get_all("Host") != [self.server.host]
                or (origin != ["http://" + self.server.host] and (write or origin is not None))
                or headers.get("Sec-Fetch-Site") not in (None, "none", "same-origin")):
            return False
        if asset:
            return True
        tokens = headers.get_all("X-Winnilab-Token", [])
        return (len(tokens) == 1 and tokens[0].isascii()
                and secrets.compare_digest(tokens[0], self.server.token))

    def data(self, value, status=200):
        self.reply(status, json.dumps(value, ensure_ascii=False).encode(), "application/json")

    def do_GET(self):
        server = self.server
        asset = self.path in server.assets
        if not self.allowed(asset=asset):
            return self.reply(403)
        if asset:
            return self.reply(200, *server.assets[self.path])
        match = re.fullmatch(r"/api/runs/(current|local|shared)(?:\?event=([1-9][0-9]{0,4}))?", self.path)
        if match and (timeline := server.runs.get(match[1])):
            event_id = int(match[2] or len(timeline.events))
            if event_id <= len(timeline.events):
                return self.data(timeline.page(event_id))
        match = re.fullmatch(r"/api/(export/|compare\?id=)(local|shared)", self.path)
        if match and (timeline := server.runs.get(match[2])):
            if match[1] == "export/":
                return self.reply(200, bundle.canonical(timeline.run), "application/json")
            return self.data(compare(server.runs["current"].run, timeline.run))
        return self.reply(404)

    def do_POST(self):
        if not self.allowed(write=True):
            return self.reply(403)
        if self.path != "/api/forks":
            return self.reply(404)
        if self.headers.get_content_type() != "application/json":
            return self.reply(415)
        lengths = self.headers.get_all("Content-Length", [])
        if (self.headers.get("Transfer-Encoding") or len(lengths) != 1
                or not re.fullmatch("[0-9]{1,4}", lengths[0]) or int(lengths[0]) > 1024):
            return self.reply(400)
        self.connection.settimeout(5)
        try:
            raw = self.rfile.read(int(lengths[0]))
            if len(raw) != int(lengths[0]):
                return self.reply(400)
            policy = self.server.fork(bundle.decode(raw))
        except bundle.ContractError as exc:
            return self.data({"error": str(exc)}, 400)
        except TimeoutError:
            return self.reply(408)
        return self.data({"id": policy})


def create_server(bundle, neutral=False, port=0):
    return Viewer(bundle, neutral, port)


def serve(bundle, neutral=False, port=0):
    with create_server(bundle, neutral, port) as server:
        print(server.url, flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
