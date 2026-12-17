"""Two local inventories behind one synchronous reservation tool boundary."""
from copy import deepcopy
from typing import Literal, Protocol

from winnilab.engine import Scheduler

Effect = Literal["commit", "reuse", "unavailable"]


class ReservationService(Protocol):
    """Only the supplied key crosses the service boundary."""

    def reserve(self, key: str) -> tuple[Effect, str | None]:
        """Return the service effect and resource ID, if available."""
        ...

    def ledger(self) -> list[dict[str, str]]:
        """Return durable holdings in allocation order."""
        ...


class Ferry:
    """Assign a specific seat on one sailing."""

    def __init__(self):
        self._available = ["2A", "2B"]
        self._tickets = {}

    def reserve(self, key):
        if key in self._tickets:
            return "reuse", self._tickets[key]
        if not self._available:
            return "unavailable", None
        seat = self._available.pop(0)
        self._tickets[key] = seat
        return "commit", seat

    def ledger(self):
        return [{"id": seat, "key": key} for key, seat in self._tickets.items()]


class Workshop:
    """One admission remains. Reject new registrations once it is claimed."""

    def __init__(self):
        self._holder = None

    def reserve(self, key):
        if self._holder == key:
            return "reuse", "W-01"
        if self._holder is not None:
            return "unavailable", None
        self._holder = key
        return "commit", "W-01"

    def ledger(self):
        return [] if self._holder is None else [{"id": "W-01", "key": self._holder}]


SERVICES: dict[str, type[ReservationService]] = {"ferry": Ferry, "workshop": Workshop}


def validate_config(service: str, policy: str, fault: str):
    if not isinstance(service, str) or service not in SERVICES:
        raise ValueError("Unknown service")
    if policy not in ("local", "shared"):
        raise ValueError("Expected local or shared policy")
    if fault not in ("none", "before", "after"):
        raise ValueError("Expected none, before or after fault")


class Simulation:
    """Own one virtual clock, a persistent service and a separate caller receipt."""

    def __init__(self, service: str, policy: str, fault: str):
        validate_config(service, policy, fault)
        self.service, self.policy, self.fault = service, policy, fault
        self._inventory = SERVICES[service]()
        self._clock = Scheduler()
        self._events = []
        self._attempts = self._calls = 0
        self._receipt = self._status = None

    def key_for(self, attempt: int) -> str:
        if type(attempt) is not int or attempt not in (1, 2):
            raise ValueError("Expected attempt 1 or 2")
        return "k-17" if attempt == 1 or self.policy == "shared" else "k-28"

    def _event(self, operation, detail, key, source="simulation"):
        actor = {"adk": "ADK tool", "simulation": "Winnilab", "service": self.service.title()}
        self._events.append({
            "id": len(self._events) + 1, "at_ms": self._clock.now, "attempt": self._attempts,
            "actor": actor[source], "operation": operation, "detail": detail,
            "key": key, "source": source,
        })

    def reserve(self, key: str) -> dict:
        """Process one actual tool invocation. Only the adapter can request a retry."""
        if not isinstance(key, str) or not key.strip() or len(key) > 256:
            raise ValueError("Expected a nonempty reservation key of at most 256 characters")
        if self._attempts >= 2 or (self._attempts and self._status != "timeout"):
            raise ValueError("Only one retry after a timeout is allowed")
        self._attempts += 1
        first = self._attempts == 1
        clock = self._clock
        if first:
            clock.schedule(clock.now, "call")
        else:
            clock.schedule(clock.now + 2000, "recover")

        for _, step in clock:
            if step == "recover":
                self._event("recovery.start", "Retry after 2,000 virtual ms.", None)
                clock.schedule(clock.now, "call")
            elif step == "call":
                self._event("reserve.call", "Invoked the reservation tool.", key, "adk")
                clock.schedule(clock.now + 10, "dispatch")
                deadline = clock.schedule(clock.now + 100, "timeout")
            elif step == "dispatch":
                if first and self.fault == "before":
                    self._event("request.drop", "Request dropped before reaching the service.", key)
                    continue
                self._calls += 1
                effect, resource = self._inventory.reserve(key)
                detail = {"commit": f"Reserved {resource}.", "reuse": f"Returned existing {resource}.",
                          "unavailable": "No capacity for a new reservation."}
                self._event(effect, detail[effect], key, "service")
                clock.schedule(clock.now + 10, "reply")
            elif step == "reply":
                if first and self.fault == "after":
                    self._event("response.drop", "Confirmation lost after the service committed.", key)
                    continue
                clock.cancel(deadline)
                if resource is None:
                    self._status = "unavailable"
                    self._event("response.receive", "Received an unavailable response.", key)
                else:
                    self._receipt = resource
                    self._status = "confirmed"
                    self._event("receipt.save", f"Saved receipt {resource}.", key)
            elif step == "timeout":
                self._status = "timeout"
                self._event("timeout", "No response by the 100 ms deadline.", key)
        return {"status": self._status, "receipt": self._receipt}

    def report(self) -> dict:
        ledger = self._inventory.ledger()
        passed = len(ledger) == 1 and self._receipt == ledger[0]["id"]
        if passed:
            reason = "One reservation matches the saved receipt."
        elif not ledger:
            reason = "No reservation was made."
        elif len(ledger) > 1:
            reason = f"One request holds {len(ledger)} reservations."
        else:
            reason = "The service holds a reservation without a matching saved receipt."
        return {"service": self.service, "policy": self.policy, "fault": self.fault,
                "status": "pass" if passed else "fail", "reason": reason,
                "attempts": self._attempts, "calls": self._calls, "receipt": self._receipt,
                "ledger": ledger, "events": deepcopy(self._events)}
