"""Drive a trusted synchronous handler against a virtual refund service."""
import re

from winnilab.engine import Scheduler

_NUMBERS = ("amount_cents", "arrival_ms", "timeout_ms", "ttl_ms", "deadline_ms")


def validate(case):
    if type(case) is not dict or case.keys() != {"version", "id", "fault", *_NUMBERS}:
        raise ValueError("Missing or unexpected case fields")
    if type(case["version"]) is not int or case["version"] != 1:
        raise ValueError("Unsupported case version")
    if type(case["id"]) is not str or not re.fullmatch("[a-z][a-z0-9-]{0,39}", case["id"]):
        raise ValueError("Invalid case id")
    fault = case["fault"]
    if type(fault) is not str or fault not in ("late", "lost", "dropped", "none"):
        raise ValueError("Unsupported fault")
    for name in _NUMBERS:
        if type(case[name]) is not int or not 1 <= case[name] <= 1_000_000:
            raise ValueError(f"{name} must be an integer from 1 to 1000000")
    timeout = case["timeout_ms"]
    if timeout <= 10 or case["deadline_ms"] <= timeout:
        raise ValueError("Expected 10 < timeout_ms < deadline_ms")
    if fault == "late" and case["arrival_ms"] <= timeout:
        raise ValueError("Late arrival_ms must exceed timeout_ms")
    if fault in ("none", "lost") and case["arrival_ms"] >= timeout:
        raise ValueError("Expected arrival_ms before timeout_ms")
    return case


def _valid_text(value):
    return type(value) is str and 0 < len(value) <= 128 and value.isprintable() and bool(value.strip())


class _Client:
    def __init__(self, case):
        self._case = case
        self._clock = Scheduler()
        self._ledger = []
        self._events = []
        self._cache = {}
        self._received = set()
        self._operations = self._calls = 0
        self._closed = False

    @property
    def deadline_ms(self):
        return self._case["deadline_ms"]

    def _operation(self):
        if self._closed:
            raise ValueError("Refund handler has returned")
        self._operations += 1
        if self._operations > 32:
            raise ValueError("Handler exceeded 32 client operations")

    def _record(self, kind, detail, key=None, receipt=None, *, at_ms=None):
        self._events.append({"at_ms": self._clock.now if at_ms is None else at_ms,
                             "kind": kind, "key": key, "receipt": receipt, "detail": detail})

    def _expire(self):
        # All entries have one TTL, so insertion order is expiry order. Expire
        # before arrivals on ties without advancing time just to empty the cache.
        for key, (expires, receipt) in list(self._cache.items()):
            if expires > self._clock.now:
                break
            del self._cache[key]
            self._record("expire", "Key expired. The refund remains in the ledger.",
                         key, receipt, at_ms=expires)

    def _arrive(self, key, first):
        label = "Original" if first else "Retry"
        if key in self._cache:
            _, receipt = self._cache[key]
            self._record("reuse", f"{label} reused the existing refund.", key, receipt)
        else:
            receipt = f"R-{len(self._ledger) + 1}"
            self._ledger.append({"id": receipt, "at_ms": self._clock.now, "key": key,
                                 "amount_cents": self._case["amount_cents"]})
            self._cache[key] = (self._clock.now + self._case["ttl_ms"], receipt)
            self._record("commit", f"{label} posted a new refund.", key, receipt)
        return receipt

    def _advance(self, target=None):
        # Only the matching queue ticket can satisfy a synchronous call. An
        # outstanding original can still post while a different call is waiting.
        for ticket, (kind, key, first) in self._clock:
            self._expire()
            if kind == "timeout":
                self._record("timeout", "No confirmation by the first request deadline.", key)
                raise TimeoutError
            if kind == "wake":
                return
            receipt = self._arrive(key, first)
            if first and self._case["fault"] == "lost":
                self._record("lost", "The service reply was lost.", key, receipt)
            elif ticket == target:
                return receipt

    def _receive(self, receipt):
        # A posted refund is not necessarily visible to the handler.
        if receipt is not None:
            self._received.add(receipt)
        return receipt

    def refund(self, key):
        self._operation()
        first = self._calls == 0
        if not _valid_text(key):
            raise ValueError("Invalid refund key")
        if first and (key != self._case["id"] or self._clock.now != 0):
            raise ValueError("First refund must use the request id at 0 ms")
        self._calls += 1
        self._record("send", "Sent the original refund." if first else "Sent a retry.", key)
        if not first:
            retry = self._clock.schedule(self._clock.now + 10, ("arrival", key, False))
            return self._receive(self._advance(retry))
        if self._case["fault"] == "dropped":
            self._record("drop", "The request never reached the service.", key)
            arrival = None
        else:
            arrival = self._clock.schedule(self._case["arrival_ms"], ("arrival", key, True))
        timer = self._clock.schedule(self._case["timeout_ms"], ("timeout", key, True))
        receipt = self._advance(arrival)
        self._clock.cancel(timer)
        return self._receive(receipt)

    def lookup(self):
        self._operation()
        if not self._calls:
            raise ValueError("Refund must be the first call")
        receipt = self._ledger[0]["id"] if self._ledger else None
        detail = "Found the original refund." if receipt else "No refund found in the ledger."
        self._record("lookup", detail, receipt=receipt)
        return self._receive(receipt)

    def wait_until(self, ms):
        self._operation()
        if not self._calls:
            raise ValueError("Refund must be the first call")
        if type(ms) is not int or not self._clock.now <= ms <= 1_000_000:
            raise ValueError("Invalid virtual wait time")
        self._record("wait", f"Waiting until {ms} ms.")
        self._advance(self._clock.schedule(ms, ("wake", None, False)))

    def _finish(self, receipt):
        self._closed = True
        if not self._calls:
            raise ValueError("Handler must call refund")
        if receipt is not None and not _valid_text(receipt):
            raise ValueError("Expected a receipt id or None")
        returned_ms = self._clock.now
        self._record("return", "Handler returned." if receipt else "No receipt returned.",
                     receipt=receipt)
        self._advance()
        effects = self._ledger
        if len(effects) != 1:
            reason = f"Expected one refund. The ledger contains {len(effects)}."
        elif effects[0]["amount_cents"] != self._case["amount_cents"]:
            reason = "Refund amount differs from the request."
        elif effects[0]["id"] != receipt:
            reason = "Returned receipt does not match the refund."
        elif receipt not in self._received:
            reason = "The handler never received this receipt from refund or lookup."
        else:
            reason = None
        return {"events": self._events, "ledger": effects, "receipt": receipt,
                "returned_ms": returned_ms, "calls": self._calls, "received_ids": sorted(self._received),
                "status": "fail" if reason else "pass",
                "reason": reason or "One refund matches the requested amount and returned receipt."}


def run(case, handler):
    """Execute a trusted local callable. A case never selects executable code."""
    client = _Client(validate(case).copy())
    try:
        receipt = handler(client, case["id"], case["amount_cents"])
    except Exception as exc:
        raise ValueError("Refund handler failed to complete") from exc
    return client._finish(receipt)
