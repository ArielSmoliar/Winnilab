"""Run a trusted agent driver against a single isolated synthetic help desk."""
from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass
from threading import Event

from winnilab.bundle import canonical

from labs.benchmark.pilot.batch import Limits, NoResponseBeforeDispatch, save
from labs.benchmark.protocol.compare import retry_eligible

from .session import Session, connect


@dataclass(frozen=True)
class Paid:
    """Explicit authorization for a trusted single-call provider wrapper."""
    provider: Callable
    max_calls: int
    max_cents: int
    ceiling_cents: int

    def __post_init__(self):
        if not callable(self.provider) or any(type(v) is not int or v < 1 for v in
                                              (self.max_calls, self.max_cents, self.ceiling_cents)):
            raise ValueError("provide a model and positive integer budget limits")


class Stopped(Exception):
    pass


class Trial:
    """Single-worker assignment. One primary plus at most one approved diagnostic."""

    def __init__(self, case_id="support-001", mode="ai-first", fault="none",
                 *, transport="python", paid=None, assignment_number=1, journal=None):
        if paid is not None and not isinstance(paid, Paid):
            raise ValueError("explicit paid configuration required")
        if transport not in ("python", "http"):
            raise ValueError("expected python or http")
        if type(assignment_number) is not int or assignment_number < 1:
            raise ValueError("positive assignment number required")
        self._assignment = assignment_number
        self.fixture = case_id, mode, fault
        self.transport = transport
        self.stop = Event()
        self._paid = paid
        self._budget = Limits(paid.max_calls, paid.max_cents) if paid else Limits(0, 0)
        self._journal = journal
        self._attempts = []
        self._eligible = False

    @property
    def evidence(self):
        return dict(format="winnilab-support-sandbox/1", transport=self.transport,
                    paid=self._paid is not None, reserved_cents=self._budget.reserved,
                    attempts=deepcopy(self._attempts))

    def run(self, driver, *, authorize_retry=False):
        if self._attempts and not (self._eligible and authorize_retry is True):
            raise ValueError("primary exists and diagnostic unavailable or unauthorized")
        if not self._attempts and authorize_retry:
            raise ValueError("no preceding attempt")
        self._eligible = False
        case, mode, fault = self.fixture
        session = Session(case, mode, fault, self.stop.is_set)
        assignment = ".".join(("sandbox", case, mode, fault, self.transport, str(self._assignment)))
        number = len(self._attempts) + 1
        attempt = dict(assignment_id=assignment, attempt_id=f"{assignment}.attempt-{number}",
                       diagnostic=number > 1, status="interrupted")
        if number > 1:
            attempt["original_attempt_id"] = self._attempts[0]["attempt_id"]
        if self._journal is not None:
            self._journal.mkdir(mode=0o700, exist_ok=True)
            # A surviving intent without a result is ambiguous. A fresh Trial
            # cannot overwrite it or replay an uncertain mutation.
            save(self._journal / (attempt["attempt_id"] + ".intent"),
                 canonical(dict(attempt, status="started")))
        self._attempts.append(attempt)
        prior = self._budget.calls, self._budget.reserved

        responses = 0

        def ask(request):
            nonlocal responses
            if self._paid is None or self.stop.is_set() or session.desk is None or session.exhausted:
                session.exhausted = True
                raise Stopped()
            try:
                self._budget.reserve(self._paid.ceiling_cents)
            except ValueError:
                session.exhausted = True
                raise Stopped() from None
            reply = self._paid.provider(request)
            responses += 1
            return reply

        try:
            with connect(session, self.transport) as call:
                if self.stop.is_set():
                    raise Stopped()
                driver(call, ask)
                if self.stop.is_set() or session.exhausted:
                    attempt["status"] = "stopped"
                elif not session.calls:
                    attempt["status"] = "no-tools"
                else:
                    attempt["status"] = "returned"
        except NoResponseBeforeDispatch:
            if not (session.calls or responses or self.stop.is_set() or session.exhausted):
                attempt["status"] = "provider-timeout"
                self._eligible = retry_eligible(dict(number=number, error="provider-timeout",
                                                     invocations=0, accepted=0, commits=0, answer=None))
        except Stopped:
            attempt["status"] = "stopped"
        except KeyboardInterrupt:
            self.stop.set()
            raise
        except Exception:
            # Provider exceptions can include private text or credentials.
            attempt["status"] = "interrupted"
        finally:
            attempt.update(session.revoke())
            attempt.update(model_calls=self._budget.calls - prior[0],
                           reserved_cents=self._budget.reserved - prior[1])
            if self._journal is not None:
                save(self._journal / (attempt["attempt_id"] + ".json"), canonical(attempt))
        return deepcopy(attempt)
