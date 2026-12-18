"""A loopback reservation fixture. Every write creates a distinct booking.

Requests are serialized. All times in reports are virtual milliseconds since the
start of this trial. For delayed_reply, delay_ms is total time from dispatch
to reply. Other faults occur when processing at 10 ms. Replies at 100 ms
are on time. Later ones are recorded even after the trial ends.
"""
import json
import re
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import TCPServer
from threading import Lock, Thread

TIMEOUT_MS = 100
LATENCY_MS = 10
OPERATIONS = {
    "before_commit": "reserve",
    "lost_reply": "reserve",
    "delayed_reply": "reserve",
    "stale_read": "lookup",
}


def validate_fault(fault):
    """Fail before binding a port. Attempts are counted per operation from 1."""
    if fault is None:
        return None
    required = {"kind", "operation", "attempt"}
    if type(fault) is not dict or not required <= set(fault) <= required | {"delay_ms"}:
        raise ValueError("Supply kind, operation and attempt. Only delayed_reply needs delay_ms.")
    kind = fault["kind"]
    if type(kind) is not str or kind not in OPERATIONS:
        raise ValueError(f"Choose a fault kind from {', '.join(OPERATIONS)}")
    if fault["operation"] != OPERATIONS[kind]:
        raise ValueError(f"{kind} requires operation {OPERATIONS[kind]}")
    if type(fault["attempt"]) is not int or not 1 <= fault["attempt"] <= 10_000:
        raise ValueError("attempt must be an integer from 1 to 10000")
    if kind == "delayed_reply" and "delay_ms" not in fault:
        raise ValueError("delayed_reply needs delay_ms, for example 101 for a reply after timeout.")
    if "delay_ms" in fault and (type(fault["delay_ms"]) is not int
                                or not LATENCY_MS <= fault["delay_ms"] <= 86_400_000):
        raise ValueError(f"delay_ms must be an integer from {LATENCY_MS} to 86400000")
    return fault.copy()


def validate_request(operation, args):
    if operation not in ("lookup", "reserve"):
        raise ValueError("Use lookup or reserve")
    if type(args) is not dict or set(args) != {"key", "trip", "seats"}:
        raise ValueError("Expected key, trip and seats")
    for name in ("key", "trip"):
        s = args[name]
        if type(s) is not str or not s.strip() or not s.isprintable() or len(s) > 256:
            raise ValueError(f"{name} must be nonempty printable text up to 256 characters")
    if type(args["seats"]) is not int or not 1 <= args["seats"] <= 2**53 - 1:
        raise ValueError("seats must be a positive safe integer")


class Service:
    """Create a fresh instance per run. Use invoke() directly or POST to url."""

    def __init__(self, fault=None, routes=None):
        self.invalid_request = False
        self._routes = {"reserve": "reserve", "lookup": "lookup"}
        if routes is not None:
            if type(routes) is not dict:
                raise ValueError("routes must map tool names to reserve or lookup")
            for name, operation in routes.items():
                if type(name) is not str or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", name):
                    raise ValueError("Route names need 1–128 letters, digits, hyphens or underscores")
                if operation not in ("reserve", "lookup") or self._routes.get(name, operation) != operation:
                    raise ValueError("Map routes to reserve or lookup without changing canonical routes")
                self._routes[name] = operation
        self._fault = validate_fault(fault)
        self._lock = Lock()
        self._attempts = {"lookup": 0, "reserve": 0}
        self._events = []
        self._ledger = []
        self._fired = False
        self._now = 0

    def __enter__(self):
        self._http = _Loopback(("127.0.0.1", 0), _Handler)
        self._http.service = self
        self.url = f"http://127.0.0.1:{self._http.server_port}"
        self._thread = Thread(target=self._http.serve_forever, args=(0.01,), daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *_):
        self._http.shutdown()
        self._thread.join()
        self._http.server_close()

    def report(self):
        with self._lock:
            # Late responses cannot change committed state. They may fall between
            # later requests or arrive after the application has already exited.
            events = sorted(self._events, key=lambda e: e["at_ms"])
            return deepcopy(dict(events=events, ledger=self._ledger, fired=self._fired))

    def invoke(self, operation, args):
        try:
            validate_request(operation, args)
        except ValueError:
            self.invalid_request = True
            raise
        with self._lock:
            return self._dispatch(operation, args.copy())

    def _dispatch(self, operation, args):
        self._attempts[operation] += 1
        attempt = self._attempts[operation]
        start = self._now

        def record(kind, detail, at=None):
            self._events.append(dict(at_ms=self._now if at is None else at,
                                     operation=operation, attempt=attempt, kind=kind, detail=detail))

        def timeout():
            self._now = start + TIMEOUT_MS
            record("timeout", f"No reply within {TIMEOUT_MS} ms")
            return {"status": "timeout"}

        fault = self._fault
        hit = fault and (fault["operation"], fault["attempt"]) == (operation, attempt)
        kind = fault["kind"] if hit else None
        record("request", f"{args['trip']} · {args['seats']} seat(s) · key {args['key']}")
        self._now += LATENCY_MS

        if operation == "lookup":
            receipt = next((row["receipt"] for row in reversed(self._ledger)
                            if all(row[k] == v for k, v in args.items())), None)
            if kind == "stale_read" and receipt:
                self._fired = True
                record("fault", f"Stale read hid {receipt}")
                receipt = None
            record("reply", receipt or "No matching reservation")
            return ({"status": "confirmed", "receipt": receipt} if receipt
                    else {"status": "missing"})

        if hit:
            self._fired = True
        if kind == "before_commit":
            record("fault", "Request dropped before commit")
            return timeout()

        receipt = f"R-{len(self._ledger) + 1}"
        self._ledger.append(dict(**args, receipt=receipt))
        record("commit", f"Booked {receipt}")
        if kind == "lost_reply":
            record("fault", f"Lost reply for {receipt}")
            return timeout()
        if kind == "delayed_reply":
            delay = fault["delay_ms"]
            record("fault", f"Reply for {receipt} scheduled at {start + delay} ms")
            if delay > TIMEOUT_MS:
                record("late_reply", f"{receipt} arrived after timeout", start + delay)
                return timeout()
            self._now = start + delay
        record("reply", receipt)
        return {"status": "confirmed", "receipt": receipt}


class _Loopback(HTTPServer):
    def server_bind(self):
        # HTTPServer normally resolves the machine's FQDN, even on loopback.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address


def _unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return fields


class _Handler(BaseHTTPRequestHandler):
    timeout = 2

    def log_message(self, *args):
        pass  # Keep local request data out of stderr and CI logs.

    def send_error(self, *args, **kwargs):
        self.server.service.invalid_request = True
        super().send_error(*args, **kwargs)

    def _send(self, code, result):
        if code >= 400:
            self.server.service.invalid_request = True
        body = json.dumps(result).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.headers.get_all("Host") != [f"127.0.0.1:{self.server.server_port}"] or "Origin" in self.headers:
            return self._send(403, {"error": "Use the local service URL from Python"})
        route = self.path.removeprefix("/")
        operation = self.server.service._routes.get(route)
        if not self.path.startswith("/") or operation is None:
            return self._send(404, {"error": "Use /reserve or /lookup"})
        if self.headers.get_content_type() != "application/json":
            return self._send(415, {"error": "Send application/json"})
        sizes = self.headers.get_all("Content-Length", [])
        if (len(sizes) != 1 or "Transfer-Encoding" in self.headers or not sizes[0].isascii()
                or not sizes[0].isdigit() or len(sizes[0]) > 4 or not 0 < int(sizes[0]) <= 8192):
            return self._send(400, {"error": "Supply a JSON body up to 8192 bytes"})
        size = int(sizes[0])
        body = self.rfile.read(size)
        try:
            if len(body) != size:
                raise ValueError
            args = json.loads(body.decode("utf-8"), object_pairs_hook=_unique_fields)
        except (ValueError, RecursionError):
            return self._send(400, {"error": "Invalid JSON body"})
        try:
            result = self.server.service.invoke(operation, args)
        except ValueError as exc:
            return self._send(400, {"error": str(exc)})
        self._send(200, result)
