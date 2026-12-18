"""Checkpoint integrity for trusted Agent Connect applications."""
from copy import deepcopy
from hashlib import sha256
from types import ModuleType
import sys

import pytest

from bring import reliability
from bring.service import Service
from winnilab import bundle


ORDER = dict(trip="coast · 1 seat(s) · key harbor", seats=3, key="A")
LOST = dict(kind="lost_reply", operation="reserve", attempt=1)
BASE = dict(agent="site_booking:original", model="scripted", expected=ORDER,
            tools={"hold": "reserve", "find": "lookup"}, tools_param="actions",
            fault=LOST, kwargs={"secret": "private value"})
FIX = dict(BASE, agent="site_booking:fixed", kwargs={},
           tools={"reserve": "reserve", "lookup": "lookup"})


@pytest.fixture(autouse=True)
def application(monkeypatch):
    app = ModuleType("site_booking")

    def external(key, trip, seats):
        raise AssertionError("Called an unpatched tool")

    def original(actions, secret):
        assert secret == "private value"
        actions["hold"](**ORDER)
        actions["find"](**ORDER)
        return actions["hold"](**ORDER)

    def fixed(actions, change=None):
        first = actions["reserve"](**ORDER)
        if change == "stop":
            return first
        if change == "operation":
            return actions["reserve"](**ORDER)
        if change == "key":
            # Even an application that swallows the error must be rejected.
            try:
                actions["lookup"](**dict(ORDER, key="B"))
            except ValueError:
                pass
        last = actions["lookup"](**ORDER)
        return last if last["status"] == "confirmed" else actions["reserve"](**ORDER)

    app.hold = app.find = app.reserve = app.lookup = external
    app.original, app.fixed = original, fixed
    monkeypatch.setitem(sys.modules, app.__name__, app)
    return app


def test_replay_only_executes_suffix_and_excludes_kwargs(monkeypatch):
    dispatch = Service._dispatch
    calls = []

    def record(self, operation, args):
        if isinstance(self, reliability._Branch):
            calls.append(operation)
        return dispatch(self, operation, args)

    monkeypatch.setattr(Service, "_dispatch", record)
    report = reliability.compare(BASE, FIX, after=1)
    assert calls == ["lookup"]
    assert report["baseline"]["verdict"] == "fail"
    assert report["candidate"]["verdict"] == "pass"
    assert report["candidate"]["ledger"] == [dict(ORDER, receipt="R-1")]
    assert report["prefix"] == [dict(operation="reserve", args=ORDER, reply={"status": "timeout"})]
    encoded = bundle.canonical(report)
    assert b"private value" not in encoded
    assert reliability.verify(bundle.decode(encoded)) == report


def test_snapshot_keeps_virtual_time_and_pending_reply():
    delayed = dict(LOST, kind="delayed_reply", delay_ms=125)
    report = reliability.compare(dict(BASE, fault=delayed), dict(FIX, fault=delayed))
    assert report["candidate"]["events"][-1]["at_ms"] == 125
    assert report["candidate"]["events"][-1]["kind"] == "late_reply"
    assert len(report["baseline"]["ledger"]) == 2
    assert len(report["candidate"]["ledger"]) == 1


def test_snapshot_preserves_attempt_numbers_and_missed_fault():
    late_fault = dict(LOST, attempt=2)
    report = reliability.compare(dict(BASE, fault=late_fault), dict(FIX, fault=late_fault))
    assert report["candidate"]["verdict"] == "inconclusive"
    assert report["baseline"]["fired"]
    control = reliability.compare(dict(BASE, fault=late_fault), dict(BASE, fault=late_fault))
    assert control["candidate"] == control["baseline"]


@pytest.mark.parametrize("change, message", [
    ("stop", "stopped"), ("key", "key"), ("operation", "operation"),
])
def test_changed_prefix_is_rejected(change, message):
    with pytest.raises(ValueError, match=message):
        reliability.compare(BASE, dict(FIX, kwargs={"change": change}))


def test_reject_nondeterminism(application):
    results = iter(["confirmed", "pending"])
    fixed = application.fixed

    def unstable(actions):
        return dict(fixed(actions), status=next(results))

    application.fixed = unstable
    with pytest.raises(ValueError, match="fresh candidate"):
        reliability.compare(BASE, FIX)


def test_incompatible_orders_and_faults():
    for candidate in (dict(FIX, expected=dict(ORDER, seats=2)), dict(FIX, fault=None)):
        with pytest.raises(ValueError, match="same"):
            reliability.compare(BASE, candidate)
    for checkpoint in (-1, 0, True, "2", 4):
        with pytest.raises(ValueError, match="(?i)checkpoint"):
            reliability.compare(BASE, FIX, after=checkpoint)


def test_verifier_rebuilds_service_evidence_without_agent_imports(monkeypatch):
    report = reliability.compare(BASE, FIX)
    monkeypatch.delitem(sys.modules, "site_booking")
    assert reliability.verify(report) == report
    with pytest.raises(ValueError, match="digest"):
        reliability.verify(dict(report, digest="bad"))
    for path, value in [
        (("prefix", 0, "reply", "status"), "confirmed"),
        (("prefix", 1, "args", "seats"), 1),
        (("baseline", "events", -1, "at_ms"), 333),
        (("baseline", "verdict"), "pass"),
        (("candidate", "ledger", 0, "seats"), True),
        (("candidate", "events", 0, "args"), None),
        (("candidate", "result", "receipt"), "invented"),
        (("candidate", "checks", "Matching receipt"), 1),
        (("candidate", "fired"), False),
        (("candidate", "fault"), None),
        (("after",), 1),
        (("after",), True),
    ]:
        changed = deepcopy(report)
        obj = changed
        for step in path[:-1]:
            obj = obj[step]
        obj[path[-1]] = value
        del changed["digest"]
        changed["digest"] = sha256(bundle.canonical(changed)).hexdigest()
        with pytest.raises(ValueError):
            reliability.verify(changed)
