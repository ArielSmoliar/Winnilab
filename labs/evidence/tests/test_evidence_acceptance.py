"""Contract oracle based on intersecting closed intervals, independent of M7."""
from copy import deepcopy

import pytest

from evidence_lab.handoff import build, extract, verify
from evidence_lab.model import analyze, case_at, evaluate
from regression import replay


def inputs(start=350, end=590, timeout=100, ttl=150, deadline=400,
           amount=4800, request="refund-482"):
    caller = dict(id=request, amount_cents=amount, timeout_ms=timeout,
                  returned_ms=timeout + 10, receipt="R-1")
    ledger = dict(id=request,
                  retry=dict(at_ms=timeout + 10, amount_cents=amount, receipt="R-1"),
                  original=dict(earliest_ms=start, latest_ms=end, amount_cents=amount, receipt="R-2"))
    return caller, ledger, dict(ttl_ms=ttl, deadline_ms=deadline)


def expected(start, end, timeout, ttl, deadline):
    """The first effect owns its key until, but excluding, its expiry."""
    retry = timeout + 10
    low = max(start, retry + 1)
    matched = end - low + 1
    assert matched > 0

    def summary(returned, *intervals):
        bands = [[max(low, left), min(end, right)] for left, right in intervals
                 if max(low, left) <= min(end, right)]
        failed = sum(b - a + 1 for a, b in bands)
        return dict(passed=matched - failed, failed=failed,
                    first_failure_ms=bands[0][0] if bands else None,
                    max_return_ms=returned, failure_ranges=bands)

    # A lookup at the exact arrival succeeds. After a miss, either request
    # may arrive first. Both sides of the 10 ms retry flight can fail.
    second = deadline + 10
    strategies = {
        "original": summary(retry, (low, end)),
        "shared": summary(retry, (retry + ttl, end)),
        "reconcile": summary(deadline if end <= deadline else second,
                             (deadline + 1, second - ttl), (second + ttl, end)),
    }
    return dict(tested=end - start + 1, matched=matched, first_ms=low, last_ms=end,
                conflicts=[], strategies=strategies)


@pytest.mark.parametrize("start,end,timeout,ttl,deadline", [
    (350, 590, 100, 150, 400),   # 210 reconcile passes, 31 failures
    (350, 590, 100, 150, 430),   # last arrival exactly at expiry
    (350, 590, 100, 150, 431),   # smallest safe deadline here
    (350, 590, 100, 180, 400),
    (350, 590, 100, 181, 400),   # smallest safe lifetime here
    (100, 113, 100, 1, 101),     # discard through the retry, inclusive
    (111, 111, 100, 1, 111),     # arrival exactly at lookup
    (259, 261, 100, 150, 400),   # shared expiry between neighboring probes
    (390, 430, 100, 3, 400),     # two disjoint failure bands
    (401, 419, 100, 1, 400),     # only the tied arrivals collapse
    (1, 1001, 11, 10, 21),       # maximum inclusive input width
    (999998, 1000000, 999980, 1, 999999),
    (1000000, 1000000, 11, 1000000, 1000000),
])
def test_closed_form_oracle(start, end, timeout, ttl, deadline):
    args = inputs(start, end, timeout, ttl, deadline)
    original = deepcopy(args)
    assert analyze(*args) == expected(start, end, timeout, ttl, deadline)
    assert args == original


def test_filter_before_converting_to_a_late_refund_case():
    args = inputs(1, 112, amount=1_000_000, request="x" * 40)
    for at in (True, None, 110, 111.0, 113, "111"):
        with pytest.raises(ValueError):
            case_at(*args, at)
    for at in (111, 112):
        assert case_at(*args, at) == dict(version=1, id="x" * 40, amount_cents=1_000_000,
                                          timeout_ms=100, fault="late", arrival_ms=at,
                                          ttl_ms=150, deadline_ms=400)


CONFLICTS = {
    "ledger.id": "another-id",
    "caller.returned_ms": 111,
    "caller.receipt": "R-9999",
    "ledger.retry.at_ms": 111,
    "ledger.retry.amount_cents": 4801,
    "ledger.retry.receipt": "R-2",
    "ledger.original.amount_cents": 4799,
    "ledger.original.receipt": "R-1",
    "ledger.original.latest_ms": 110,
}


def change(args, path, value):
    group, *parts = path.split(".")
    target = dict(zip(("caller", "ledger", "settings"), args))[group]
    for key in parts[:-1]:
        target = target[key]
    target[parts[-1]] = value


@pytest.mark.parametrize("paths", [[p] for p in CONFLICTS] + [list(CONFLICTS)])
def test_conflicts_are_inconclusive_and_never_execute_a_handler(paths):
    args = inputs(90, 112)
    for path in paths:
        change(args, path, CONFLICTS[path])
    width = args[1]["original"]["latest_ms"] - 90 + 1
    assert analyze(*args) == dict(tested=width, matched=0, first_ms=None, last_ms=None,
                                  conflicts=paths, strategies={})
    with pytest.raises(ValueError):
        case_at(*args, 111)
    with pytest.raises(ValueError):
        evaluate(*args, lambda *_: pytest.fail("handler saw incompatible inputs"))


@pytest.mark.parametrize("path,value", [
    ("caller.timeout_ms", 10), ("caller.amount_cents", True), ("caller.id", "a" * 41),
    ("caller.receipt", "R-01"), ("ledger.id", "A"), ("ledger.retry.at_ms", 110.0),
    ("ledger.retry.debug", True), ("ledger.original.amount_cents", 1_000_001),
    ("ledger.original.receipt", "R-10000"), ("ledger.original.earliest_ms", 0),
    ("ledger.original.latest_ms", 349), ("ledger.original.latest_ms", 1351),
    ("settings.ttl_ms", True), ("settings.deadline_ms", 100),
])
def test_invalid_field_names_are_reported(path, value):
    args = inputs()
    change(args, path, value)
    with pytest.raises(ValueError) as error:
        analyze(*args)
    assert path.split(".")[-1] in str(error.value)


def test_custom_handler_observes_every_viable_arrival_only_once():
    calls = []

    def lookup_only(client, request_id, amount_cents):
        calls.append((request_id, amount_cents))
        try:
            return client.refund(request_id)
        except TimeoutError:
            client.wait_until(113)
            return client.lookup()

    args = inputs(95, 115, amount=153, request="trial-2")
    assert evaluate(*args, lookup_only) == dict(passed=3, failed=2, first_failure_ms=114,
                                              max_return_ms=113, failure_ranges=[[114, 115]])
    assert calls == [("trial-2", 153)] * 5


def test_extraction_preserves_the_crossing_between_two_failure_bands():
    saved = build(*inputs(390, 430, ttl=3))
    assert verify(saved)["report"] == expected(390, 430, 100, 3, 400)
    assert extract(saved, "reconcile")["case"]["arrival_ms"] == 401
    for at, status in ((400, "pass"), (401, "fail"), (407, "fail"), (408, "pass"),
                       (410, "pass"), (412, "pass"), (413, "fail")):
        archived = extract(saved, "reconcile", at)
        assert archived["case"]["arrival_ms"] == at
        assert replay(archived)["status"] == status


def test_handoff_rejects_even_type_only_edits_before_extraction():
    saved = build(*inputs(590, 590))
    assert saved["report"]["matched"] == 1
    saved["report"]["matched"] = True
    with pytest.raises(ValueError, match="matched"):
        verify(saved)
    with pytest.raises(ValueError, match="matched"):
        extract(saved, "reconcile")
