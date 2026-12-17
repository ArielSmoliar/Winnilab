"""One reservation intent, up to two sends, and a bounded response cache."""
from winnilab.engine import Scheduler
from winnilab_lab.services import Ferry, Workshop

SERVICES = ("ferry", "workshop")
FAULTS = ("none", "request", "reply", "late")
DELAYS = (0, 50, 150, 350)
TTLS = (100, 150, 250, 500)
POLICIES = ("local", "shared", "reconcile")


class _Inventory:
    """Keep permanent allocations independent of the caller's expiring key."""

    def __init__(self, service):
        self.model = {"ferry": Ferry, "workshop": Workshop}[service]()
        self.owners = {}

    def allocate(self, intent, key):
        # A cache miss is a new allocation even when the public key was used before.
        allocation = f"allocation-{len(self.owners) + 1}"
        effect, resource = self.model.reserve(allocation)
        if effect == "commit":
            self.owners[allocation] = (intent, key)
        return resource

    def ledger(self, intent):
        rows = []
        for item in self.model.ledger():
            owner, key = self.owners[item["key"]]
            if owner == intent:
                rows.append({"id": item["id"], "key": key})
        return rows


def simulate(service, fault, delay, ttl, policy):
    """Run one grid cell in virtual milliseconds, including any outstanding late work."""
    for name, value, choices in (("service", service, SERVICES), ("fault", fault, FAULTS),
                                 ("delay", delay, DELAYS), ("ttl", ttl, TTLS),
                                 ("policy", policy, POLICIES)):
        if type(value) is not type(choices[0]) or value not in choices:
            raise ValueError(f"Unsupported {name}")

    clock = Scheduler()
    inventory = _Inventory(service)
    intent = "reservation-17"
    provider = service.title()
    cache = {}
    events = []
    receipt = None
    calls = 0

    def record(actor, operation, detail, key=None):
        events.append({"id": len(events) + 1, "at_ms": clock.now, "actor": actor,
                       "operation": operation, "detail": detail, "key": key})

    clock.schedule(0, ("send", 1, None))
    deadline = clock.schedule(100, ("timeout", 1, None))
    for _, (step, attempt, result) in clock:
        first = attempt == 1
        key = "k-28" if policy == "local" and not first else "k-17"
        now = clock.now
        if step == "send":
            detail = "Sent the original request." if first else "Sent the retry."
            record("Caller", "reserve.send", detail, key)
            clock.schedule(now + 10, ("dispatch", attempt, None))
        elif step == "dispatch" and first and fault == "request":
            record("Network", "request.drop", "The request never reached the service.", key)
        elif step == "dispatch" and first and fault == "late":
            record("Network", "request.delay", "Original request delayed until 370 ms.", key)
            clock.schedule(370, ("late", attempt, None))
        elif step in ("dispatch", "late"):
            calls += 1
            if step == "late":
                record(provider, "request.late", "The original request finally arrived.", key)
            if key in cache:
                committed, resource = cache[key]
                age = now - committed
                if age >= ttl:
                    del cache[key]
                    record(provider, "cache.expired",
                           f"Key expired at {committed + ttl} ms. {resource} is still held.", key)
                else:
                    record(provider, "cache.hit",
                           f"Key is {age} ms old. Returned {resource} within its {ttl} ms lifetime.", key)
            if key not in cache:
                resource = inventory.allocate(intent, key)
                if resource is None:
                    record(provider, "unavailable", "No capacity for a new reservation.", key)
                else:
                    cache[key] = (now, resource)
                    record(provider, "commit",
                           f"Reserved {resource}. The key expires at {now + ttl} ms.", key)
            clock.schedule(now + 10, ("reply", attempt, resource))
        elif step == "reply":
            if first and fault == "reply":
                record("Network", "reply.drop", f"Lost the confirmation for {result}.", key)
            elif first and fault == "late":
                reply = result or "unavailable"
                record("Caller", "reply.ignored", f"Ignored the timed-out original reply ({reply}).", key)
            elif result is None:
                record("Caller", "reply.unavailable", "Retry rejected. No receipt saved.", key)
            else:
                if first:
                    clock.cancel(deadline)
                receipt = result
                record("Caller", "receipt.save", f"Saved receipt {receipt}.", key)
        elif step == "timeout":
            record("Caller", "timeout", f"No reply by 100 ms. Wait {delay} ms before recovery.", key)
            action = "lookup" if policy == "reconcile" else "send"
            clock.schedule(now + delay, (action, 2, None))
        elif step == "lookup":
            record("Caller", "lookup.send", "Check durable holdings for the original intent.")
            clock.schedule(now + 20, ("lookup.result", attempt, None))
        elif step == "lookup.result":
            calls += 1
            matches = inventory.ledger(intent)
            if matches:
                receipt = matches[0]["id"]
                record(provider, "lookup.hit", f"Found {receipt} in the durable ledger.")
                record("Caller", "receipt.save", f"Saved receipt {receipt} without a retry.", key)
            else:
                record(provider, "lookup.miss", "No matching reservation at lookup time.")
                clock.schedule(now, ("send", attempt, None))

    ledger = inventory.ledger(intent)
    if len(ledger) > 1:
        failure = "duplicate"
        reason = "Two reservations are held for one request."
    elif not ledger or receipt != ledger[0]["id"]:
        failure = "missing_receipt"
        reason = "The service holds a reservation but the caller has no matching receipt."
    else:
        failure = None
        reason = "One reservation matches the saved receipt."
    return {"service": service, "fault": fault, "delay": delay, "ttl": ttl, "policy": policy,
            "status": "fail" if failure else "pass", "failure": failure, "reason": reason,
            "held": len(ledger), "receipt": receipt, "calls": calls, "elapsed": clock.now,
            "ledger": ledger, "events": events}
