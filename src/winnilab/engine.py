"""Virtual clock and bounded, causal event history.

schedule -> heap (due_ms, seq, message) -> dispatch -> record
   ^                                         |
   +----------- outgoing messages -----------+
"""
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


class History:
    def __init__(self, scenario, label):
        self.scenario = scenario
        self.label = label
        self.events = []
        self._ids = set()
        self._bytes = 0
        self._pending = {"status": "inconclusive", "reason": "Pending"}

    def record(self, clock, seq, component, operation, parents, inputs, output, changes,
               *, attempt=0, discriminator=None, checks=None):
        intent = self.scenario["request"]["id"]
        name = f"{intent}/{operation}"
        if discriminator is not None:
            name += f"/{discriminator}"
        if attempt:
            name += f"/attempt/{attempt}"
        if len(name) > 256:
            name = sha256(name.encode()).hexdigest()
        if name in self._ids:
            raise bundle.ContractError(f"Duplicate logical_id at event {clock.executed}")
        event = {"id": clock.executed, "at_ms": clock.now, "seq": seq,
                 "component": component, "operation": operation, "attempt": attempt,
                 "logical_id": name, "intent_id": intent, "parents": parents,
                 "input": inputs, "output": output, "changes": changes, "provenance": "computed"}
        # Measure the envelope once using the real schema and fixed-size digests.
        # Later rows add exactly a comma and their bytes. Replace pending checks at completion.
        if not self.events:
            first = bundle.make_bundle(self.scenario, [event], self._pending, label=self.label)
            self._bytes = len(bundle.canonical(first))
        else:
            self._bytes += 1 + len(bundle.canonical(event))
        if checks is not None:
            self._bytes += len(bundle.canonical(checks)) - len(bundle.canonical(self._pending))
        if self._bytes > bundle.MAX_BYTES:
            raise bundle.ContractError(f"Bundle exceeds 16 MiB, last valid event {len(self.events)}")
        self._ids.add(name)
        self.events.append(event)

    def finish(self, checks):
        return bundle.make_bundle(self.scenario, self.events, checks, label=self.label)
