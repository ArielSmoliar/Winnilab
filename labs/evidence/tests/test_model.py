"""The comparison must use observed outcomes from each M7 replay."""
from copy import deepcopy

import pytest
import regression
from regression.handlers import HANDLERS

from evidence_lab.model import analyze, case_at, evaluate


@pytest.fixture
def incident():
    caller = {"id": "refund-482", "amount_cents": 4800, "timeout_ms": 100,
              "returned_ms": 110, "receipt": "R-1"}
    ledger = {"id": "refund-482", "retry": {"at_ms": 110, "amount_cents": 4800, "receipt": "R-1"},
              "original": {"earliest_ms": 350, "latest_ms": 590,
                           "amount_cents": 4800, "receipt": "R-2"}}
    return caller, ledger, {"ttl_ms": 150, "deadline_ms": 400}


def test_default_window_and_boundary_changes(incident):
    original = deepcopy(incident)
    report = analyze(*incident)
    assert incident == original
    assert report["tested"] == report["matched"] == 241
    assert report["strategies"]["reconcile"] == {
        "passed": 210, "failed": 31, "first_failure_ms": 560,
        "max_return_ms": 410, "failure_ranges": [[560, 590]]}
    assert report["strategies"]["original"] == report["strategies"]["shared"]
    assert report["strategies"]["original"]["failed"] == 241
    settings = incident[2]
    settings["deadline_ms"] = 430
    assert analyze(*incident)["strategies"]["reconcile"]["failure_ranges"] == [[590, 590]]
    settings["deadline_ms"] = 431
    assert analyze(*incident)["strategies"]["reconcile"]["first_failure_ms"] is None
    settings.update(deadline_ms=400, ttl_ms=181)
    assert analyze(*incident)["strategies"]["reconcile"]["failure_ranges"] == []
    settings.update(ttl_ms=5)
    assert analyze(*incident)["strategies"]["reconcile"]["failure_ranges"] == [[401, 405], [415, 590]]


def test_compatible_suffix_runs_each_handler_in_m7(monkeypatch, incident):
    incident[1]["original"].update(earliest_ms=108, latest_ms=112)
    calls = []
    check = regression.check

    def traced(case, handler):
        calls.append((case["arrival_ms"], handler))
        return check(case, handler)

    monkeypatch.setattr(regression, "check", traced)
    report = analyze(*incident)
    assert (report["tested"], report["matched"], report["first_ms"], report["last_ms"]) == (5, 2, 111, 112)
    assert calls == [(t, handler) for t in (111, 112) for handler in HANDLERS.values()]
    assert report["strategies"]["shared"]["passed"] == 2
    for time in (False, 110, 111.0, 113):
        with pytest.raises(ValueError, match="arrival_ms"):
            case_at(*incident, time)
    assert case_at(*incident, 111) == {
        "version": 1, "id": "refund-482", "amount_cents": 4800, "fault": "late",
        "arrival_ms": 111, "timeout_ms": 100, "ttl_ms": 150, "deadline_ms": 400}


def test_m7_reproduction_drift_blocks_comparison(monkeypatch, incident):
    check = regression.check

    def changed(case, handler):
        result = check(case, handler)
        if handler is HANDLERS["original"]:
            result["ledger"][0]["amount_cents"] += 1
        return result

    monkeypatch.setattr(regression, "check", changed)
    with pytest.raises(ValueError, match="reproduce"):
        analyze(*incident)


def test_callable_runs_for_every_match_and_must_receive_the_id(incident):
    incident[1]["original"].update(earliest_ms=399, latest_ms=402)
    calls = []

    def guess(client, request_id, amount_cents):
        calls.append((request_id, amount_cents))
        try:
            return client.refund(request_id)
        except TimeoutError:
            return "R-1"

    assert evaluate(*incident, guess) == {
        "passed": 0, "failed": 4, "first_failure_ms": 399,
        "max_return_ms": 100, "failure_ranges": [[399, 402]]}
    assert calls == [("refund-482", 4800)] * 4
    with pytest.raises(ValueError, match="handler"):
        evaluate(*incident, "shared")


def test_conflicts_are_ordered_and_do_not_execute_any_handler(incident):
    caller, ledger, _ = incident
    caller.update(returned_ms=121, receipt="R-2")
    ledger.update(id="different")
    ledger["retry"].update(at_ms=121, amount_cents=4900, receipt="R-2")
    ledger["original"].update(earliest_ms=109, latest_ms=110, amount_cents=1, receipt="R-1")
    conflicts = ["ledger.id", "caller.returned_ms", "caller.receipt", "ledger.retry.at_ms",
                 "ledger.retry.amount_cents", "ledger.retry.receipt", "ledger.original.amount_cents",
                 "ledger.original.receipt", "ledger.original.latest_ms"]
    assert analyze(*incident) == {"tested": 2, "matched": 0, "first_ms": None, "last_ms": None,
                                  "strategies": {}, "conflicts": conflicts}
    with pytest.raises(ValueError, match="ledger.id"):
        evaluate(*incident, lambda *_: pytest.fail("must not run"))
    with pytest.raises(ValueError, match="ledger.id"):
        case_at(*incident, 109)


@pytest.mark.parametrize("path,value", [
    ("caller.id", "a" * 41), ("ledger.id", "A"), ("caller.receipt", "R-01"),
    ("ledger.original.receipt", "R-12345"), ("caller.timeout_ms", 10),
    ("caller.amount_cents", True), ("caller.returned_ms", 110.0),
    ("ledger.retry.at_ms", 1_000_001), ("ledger.retry.amount_cents", "4800"),
    ("ledger.original.latest_ms", 349), ("ledger.original.latest_ms", 1351),
    ("settings.deadline_ms", 100), ("settings.ttl_ms", -1), ("settings.extra", None),
    ("ledger.retry", []), ("ledger.retry.extra", "x"),
])
def test_invalid_data_reports_field(incident, path, value):
    root, *parts = path.split(".")
    obj = dict(zip(("caller", "ledger", "settings"), incident))[root]
    for name in parts[:-1]:
        obj = obj[name]
    obj[parts[-1]] = value
    with pytest.raises(ValueError) as exc:
        analyze(*incident)
    assert path in str(exc.value)
