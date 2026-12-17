"""A two-tool reservation contract. All service time is virtual."""
import json
from copy import deepcopy
from typing import Protocol

from winnilab.engine import Scheduler

FAULTS = ("Lost confirmation", "Late arrival", "Request lost", "No fault")
SERVICES = {"Ferry": ("2A", "2B"), "Workshop": ("W-01",)}
POLICIES = ("baseline", "candidate")


class Adapter(Protocol):
    async def dispatch(self, agent, calls: list[tuple[str, str]], invoke) -> list[dict]:
        """Run the mapped calls in order and return the results observed in the SDK."""
        ...


class Service(Protocol):
    def lookup(self, key: str) -> dict: ...
    def reserve(self, key: str) -> dict: ...
    def ledger(self) -> dict[str, str]:
        """Map each committed request key to its receipt."""
        ...


class Inventory:
    def __init__(self, items):
        self.items = tuple(items)
        self.bookings = {}

    def lookup(self, key):
        return {"available": len(self.items) - len(self.bookings)}

    def reserve(self, key):
        if key not in self.bookings:
            if len(self.bookings) == len(self.items):
                return {"status": "full"}
            self.bookings[key] = self.items[len(self.bookings)]
        return {"status": "confirmed", "receipt": self.bookings[key]}

    def ledger(self):
        return self.bookings.copy()


class Trial:
    def __init__(self, service, fault, calls):
        self.service, self.fault, self.calls = service, fault, calls
        self.clock = Scheduler()
        self.events, self.responses = [], []

    def record(self, actor, action, detail):
        self.events.append(dict(time=f"{self.clock.now} ms", actor=actor,
                                action=action, detail=detail))

    def invoke(self, name, key):
        index = len(self.responses)
        if index >= len(self.calls) or (name, key) != self.calls[index]:
            raise ValueError("Unexpected tool call, order or key")
        # A late original stays queued even after the caller receives a receipt.
        if index == 2 and self.responses[1] != {"status": "timeout"}:
            raise ValueError("Retry requires a timeout")
        self.record("Agent", name, f"Key {key}")
        fault = self.fault if index == 1 else "No fault"
        if index == 0:
            self.clock.schedule(5, ("lookup", key))
        elif fault == "Request lost":
            self.clock.schedule(self.clock.now + 10, ("drop", key))
        else:
            delay = 350 if fault == "Late arrival" else 10
            self.clock.schedule(self.clock.now + delay, ("reserve", key))
        deadline = self.clock.schedule(self.clock.now + 100, ("timeout", key))
        for _, (op, request) in self.clock:
            if op == "lookup":
                result = self.service.lookup(request)
                self.record("Service", "Availability", f"{result['available']} remaining")
            elif op == "drop":
                self.record("Network", "Request lost", "The service saw no request.")
                continue
            elif op == "timeout":
                self.record("Agent", "Timeout", "No reply within 100 ms.")
                result = {"status": "timeout"}
            else:
                result = self.commit(request)
                if fault == "Lost confirmation":
                    self.record("Network", "Reply lost", "The booking remains on the ledger.")
                    continue
                detail = ("Duplicate rejected · No receipt returned" if result.get("status") == "duplicate"
                          else result.get("receipt", "No capacity"))
                self.record("Agent", "Reply", detail)
            self.clock.cancel(deadline)
            self.responses.append(deepcopy(result))
            return deepcopy(result)
        raise RuntimeError("Missing scheduled reply")

    def commit(self, key):
        known = key in self.service.ledger()
        result = self.service.reserve(key)
        if result.get("status") == "duplicate":
            if not known or result.get("receipt") is not None:
                raise ValueError("Expected a repeated key without a receipt")
            self.record("Service", "Duplicate rejected", "Key already used · No receipt returned")
            return result
        receipt = result.get("receipt")
        action = ("Reuse" if known else "Book") if receipt else "Full"
        self.record("Service", action, f"{key} · {receipt or 'No capacity'}")
        return result

    def finish(self, observed):
        def canonical(value):
            return json.dumps(value, sort_keys=True, allow_nan=False)

        if len(self.responses) != len(self.calls) or canonical(observed) != canonical(self.responses):
            raise ValueError("SDK observations differ from simulated replies")
        for _, (op, key) in self.clock:
            if op != "reserve":
                raise ValueError("Unexpected pending event")
            self.record("Network", "Late arrival", "Original request arrives after the retry.")
            self.commit(key)
        ledger = self.service.ledger()
        receipt = observed[-1].get("receipt")
        checks = {
            "Exactly one booking": len(ledger) == 1,
            "Receipt on file": bool(receipt) and receipt in ledger.values(),
        }
        summary = (f"{len(ledger)} booking{'s' if len(ledger) != 1 else ''} · "
                   + (f"Receipt {receipt}" if receipt else "No receipt"))
        return dict(events=self.events, checks=checks, summary=summary,
                    ledger=deepcopy(ledger), responses=deepcopy(observed))


async def run_sdk(adapter: Adapter, agent, fault, policy, *, service="Ferry",
                  tools=("lookup", "reserve"), factory=None, retry_key=None):
    """Use a fresh service for each run. Bind tool names in read, write order."""
    if fault not in FAULTS or policy not in POLICIES:
        raise ValueError("Unknown fault or policy")
    if (not isinstance(tools, (list, tuple)) or len(tools) != 2
            or not all(isinstance(t, str) and t.strip() for t in tools) or tools[0] == tools[1]):
        raise ValueError("Map two distinct named tools")
    if factory is None and service not in SERVICES:
        raise ValueError("Unknown inventory")
    inventory = factory() if factory is not None else Inventory(SERVICES[service])
    if inventory.ledger():
        raise ValueError("Expected an empty inventory")
    key = "trip-17"
    calls = [(tools[0], key), (tools[1], key)]
    if fault != "No fault":
        retry = retry_key(key) if retry_key is not None else ("retry-28" if policy == "baseline" else key)
        if not isinstance(retry, str) or not retry.strip() or len(retry) > 128:
            raise ValueError("Invalid retry key")
        calls.append((tools[1], retry))
    trial = Trial(inventory, fault, calls.copy())
    results = await adapter.dispatch(agent, calls, trial.invoke)
    return trial.finish(results)
