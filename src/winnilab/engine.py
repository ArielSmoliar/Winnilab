"""Virtual clock and bounded, causal event history.

schedule -> heap (due_ms, seq, message) -> dispatch -> record
   ^                                         |
   +----------- outgoing messages -----------+
"""
from copy import deepcopy
import heapq
from hashlib import sha256

from . import bundle


class Scheduler:
    """One pending queue. Sequence numbers are never reused, even after cancellation."""

    def __init__(self):
        self.now = self.next_seq = self.executed = 0
        self._pending = []

    def schedule(self, due_ms, message):
        if type(due_ms) is not int or not 0 <= due_ms <= bundle.MAX_INTEGER:
            raise bundle.ContractError("due_ms must be a nonnegative safe integer")
        if due_ms < self.now:
            raise bundle.ContractError("Cannot schedule in the past")
        if len(self._pending) >= bundle.MAX_EVENTS:
            raise bundle.ContractError(f"Pending limit {bundle.MAX_EVENTS}, last valid event {self.executed}")
        seq = self.next_seq
        self.next_seq += 1
        heapq.heappush(self._pending, (due_ms, seq, message))
        return seq

    def cancel(self, seq):
        # On worker exit, release its local callback and queue slot immediately.
        self._pending = [item for item in self._pending if item[1] != seq]
        heapq.heapify(self._pending)

    def __iter__(self):
        while self._pending:
            if self.executed >= bundle.MAX_EVENTS:
                raise bundle.ContractError(f"Event limit {bundle.MAX_EVENTS}, last valid event {self.executed}")
            self.now, seq, message = heapq.heappop(self._pending)
            self.executed += 1
            yield seq, message

    def snapshot(self):
        return [{"at_ms": at, "seq": seq, "component": component, "operation": operation,
                 "parents": parents, "input": data, "attempt": attempt}
                for at, seq, (component, operation, parents, data, attempt) in sorted(self._pending)]

    @classmethod
    def restore(cls, checkpoint):
        clock = cls()
        clock.now = checkpoint["clock_ms"]
        clock.executed = checkpoint["event"] - 1
        clock.next_seq = checkpoint["next_seq"]
        for job in checkpoint["queue"]:
            message = (job["component"], job["operation"], job["parents"], job["input"], job["attempt"])
            heapq.heappush(clock._pending, (job["at_ms"], job["seq"], message))
        return clock


def logical_id(intent, operation, discriminator=None, attempt=0):
    name = f"{intent}/{operation}"
    if discriminator is not None:
        name += f"/{discriminator}"
    if attempt:
        name += f"/attempt/{attempt}"
    return sha256(name.encode()).hexdigest() if len(name) > 256 else name


class History:
    def __init__(self, scenario, label, *, recordings=None, checkpoint=None, lineage=None, prefix=()):
        self.scenario = scenario
        self.options = dict(label=label, recordings=recordings, checkpoint=checkpoint, lineage=lineage)
        self.events = [dict(deepcopy(e), provenance="inherited") for e in prefix]
        self._ids = {event["logical_id"] for event in self.events}
        self._pending = {"status": "inconclusive", "reason": "Pending"}
        envelope = bundle.envelope(scenario, self.events, self._pending, **self.options)
        self._bytes = len(bundle.canonical(envelope))

    def save_checkpoint(self, snapshot):
        self.options["checkpoint"] = snapshot
        self._bytes += len(bundle.canonical(snapshot)) - len(b"null")
        self._check_size()

    def _check_size(self):
        if self._bytes > bundle.MAX_BYTES:
            raise bundle.ContractError(f"Bundle exceeds 16 MiB, last valid event {len(self.events)}")

    def record(self, clock, seq, component, operation, parents, inputs, output, changes,
               *, attempt=0, discriminator=None, checks=None, provenance="computed"):
        intent = self.scenario["request"]["id"]
        name = logical_id(intent, operation, discriminator, attempt)
        if name in self._ids:
            raise bundle.ContractError(f"Duplicate logical_id at event {clock.executed}")
        event = {"id": clock.executed, "at_ms": clock.now, "seq": seq,
                 "component": component, "operation": operation, "attempt": attempt,
                 "logical_id": name, "intent_id": intent, "parents": parents,
                 "input": inputs, "output": output, "changes": changes, "provenance": provenance}
        self._bytes += len(bundle.canonical(event)) + int(bool(self.events))
        if checks is not None:
            self._bytes += len(bundle.canonical(checks)) - len(bundle.canonical(self._pending))
        self._check_size()
        self._ids.add(name)
        self.events.append(event)

    def finish(self, checks):
        return bundle.make_bundle(self.scenario, self.events, checks, **self.options)
