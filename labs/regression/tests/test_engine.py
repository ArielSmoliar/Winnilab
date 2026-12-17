"""Regression contract for the trusted handler seam and the simulated ledger."""
import json

import pytest

from regression.engine import run, validate
from regression.handlers import HANDLERS, original, reconcile, shared

CASE = {"version": 1, "id": "refund-482", "amount_cents": 4800, "fault": "late",
        "arrival_ms": 370, "timeout_ms": 100, "ttl_ms": 150, "deadline_ms": 400}


def timeline(result):
    return [(e["at_ms"], e["kind"]) for e in result["events"]]


def test_late_effect_after_return_and_exact_portable_result():
    before = CASE.copy()
    result = run(CASE, original)
    assert tuple(HANDLERS) == ("original", "shared", "reconcile")
    assert result.keys() == {"events", "ledger", "receipt", "received_ids",
                             "returned_ms", "calls", "status", "reason"}
    assert result["received_ids"] == ["R-1"]
    assert all(e.keys() == {"at_ms", "kind", "key", "receipt", "detail"} for e in result["events"])
    assert result["receipt"] == "R-1" and result["returned_ms"] == 110
    assert result["status"] == "fail" and len(result["ledger"]) == 2
    first, second = result["ledger"]
    assert first["key"] != second["key"]
    assert second == {"id": "R-2", "key": CASE["id"], "amount_cents": 4800, "at_ms": 370}
    assert timeline(result)[-1] == (370, "commit")
    assert json.loads(json.dumps(result)) == run(CASE, original)
    assert CASE == before


@pytest.mark.parametrize("arrival,ttl,shared_ok,reconcile_ok", [
    (101, 150, True, True), (110, 150, True, True), (259, 150, True, True),
    (260, 150, False, True), (370, 150, False, True), (370, 300, True, True),
    (400, 150, False, True), (410, 150, False, True), (450, 150, False, True),
    (559, 150, False, True), (560, 150, False, False), (560, 300, False, True),
])
def test_delayed_original_and_exclusive_expiry(arrival, ttl, shared_ok, reconcile_ok):
    case = dict(CASE, arrival_ms=arrival, ttl_ms=ttl)
    for handler, passes in ((original, False), (shared, shared_ok), (reconcile, reconcile_ok)):
        result = run(case, handler)
        assert (result["status"] == "pass") == passes
        assert len(result["ledger"]) == (1 if passes else 2)
        assert result["calls"] == (1 if handler is reconcile and arrival <= 400 else 2)
        assert timeline(result) == sorted(timeline(result), key=lambda e: e[0])


def test_tied_arrivals_follow_insertion_order_and_return_the_retry_receipt():
    case = dict(CASE, arrival_ms=110)
    fresh = run(case, original)
    assert [item["key"] for item in fresh["ledger"]] == [CASE["id"], CASE["id"] + "-retry"]
    assert fresh["receipt"] == "R-2"
    assert timeline(run(case, shared))[-3:] == [(110, "commit"), (110, "reuse"), (110, "return")]
    tied = run(dict(CASE, arrival_ms=560), reconcile)
    assert timeline(tied)[-2:] == [(560, "expire"), (560, "commit")]


@pytest.mark.parametrize("fault", ["none", "lost", "dropped"])
def test_other_delivery_faults(fault):
    case = dict(CASE, fault=fault, arrival_ms=20)
    for handler in HANDLERS.values():
        result = run(case, handler)
        assert result["status"] == ("fail" if fault == "lost" and handler is original else "pass")
        if fault == "none":
            assert timeline(result) == [(0, "send"), (20, "commit"), (20, "return")]
        elif fault == "dropped":
            assert result["calls"] == 2 and (0, "drop") in timeline(result)
            assert result["returned_ms"] == (410 if handler is reconcile else 110)
        elif handler is reconcile:
            assert (20, "lost") in timeline(result)
            assert (170, "expire") in timeline(result)
            assert timeline(result)[-2:] == [(400, "lookup"), (400, "return")]
            assert result["calls"] == 1 and result["receipt"] == "R-1"


def test_reuse_does_not_extend_ttl():
    def retry(client, request_id, amount_cents):
        assert amount_cents == 4800
        client.refund(request_id)
        client.wait_until(159)
        assert client.refund(request_id) == "R-1"
        return client.refund(request_id)

    result = run(dict(CASE, fault="none", arrival_ms=20), retry)
    assert result["status"] == "fail"
    assert timeline(result)[-3:] == [(170, "expire"), (179, "commit"), (179, "return")]


@pytest.mark.parametrize("reply", [None, "R-99"])
def test_one_effect_alone_cannot_pass(reply):
    def custom(client, request_id, amount_cents):
        client.refund(request_id)
        return reply

    result = run(dict(CASE, fault="none", arrival_ms=20), custom)
    assert result["status"] == "fail" and len(result["ledger"]) == 1


@pytest.mark.parametrize("patch", [
    {"version": True}, {"id": "Not valid"}, {"id": "a" * 41}, {"id": None}, {"fault": "other"},
    {"amount_cents": False}, {"amount_cents": 1_000_001}, {"ttl_ms": 0}, {"arrival_ms": 100},
    {"timeout_ms": 10}, {"deadline_ms": 100}, {"deadline_ms": 400.0}, {"fault": "none"},
    {"fault": "lost"}, {"extra": "unknown"},
])
def test_validate_before_dispatch(patch):
    with pytest.raises(ValueError):
        run(CASE | patch, lambda *_: pytest.fail("invalid case reached handler"))


def test_required_fields():
    with pytest.raises(ValueError):
        validate({})


@pytest.mark.parametrize("handler", [
    None, lambda *_: None, lambda c, i, a: c.refund("wrong"), lambda c, i, a: c.lookup(),
    lambda c, i, a: c.wait_until(1), lambda c, i, a: 1 / 0,
    lambda c, i, a: (c.refund(i), True)[1], lambda c, i, a: c.refund(i) and c.refund(" "),
    lambda c, i, a: c.refund(i) and c.wait_until(False),
    lambda c, i, a: c.refund(i) and c.wait_until(19),
])
def test_invalid_handlers_are_errors(handler):
    with pytest.raises(ValueError):
        run(dict(CASE, fault="none", arrival_ms=20), handler)


def test_operation_budget_includes_reads():
    def lookup_many(count):
        def handler(client, request_id, amount_cents):
            receipt = client.refund(request_id)
            for _ in range(count):
                client.lookup()
            return receipt
        return handler

    case = dict(CASE, fault="none", arrival_ms=20)
    assert run(case, lookup_many(31))["status"] == "pass"
    with pytest.raises(ValueError):
        run(case, lookup_many(32))


def test_retained_client_cannot_change_a_completed_report():
    retained = []

    def capture(client, request_id, amount_cents):
        retained.append(client)
        return client.refund(request_id)

    report = run(dict(CASE, fault="none", arrival_ms=20), capture)
    before = json.dumps(report)
    with pytest.raises(ValueError):
        retained[0].refund("another-key")
    assert json.dumps(report) == before


@pytest.mark.parametrize("fault,arrival", [("lost", 20), ("late", 370)])
def test_matching_guess_after_timeout_cannot_pass(fault, arrival):
    def guess(client, request_id, amount_cents):
        try:
            return client.refund(request_id)
        except TimeoutError:
            return "R-1"

    result = run(dict(CASE, fault=fault, arrival_ms=arrival), guess)
    assert result["ledger"][0]["id"] == result["receipt"] == "R-1"
    assert result["received_ids"] == []
    assert result["status"] == "fail" and "never received" in result["reason"]


def test_late_effect_visible_only_after_lookup():
    def wait_and_guess(client, request_id, amount_cents):
        try:
            return client.refund(request_id)
        except TimeoutError:
            assert client.lookup() is None
            client.wait_until(client.deadline_ms)
            return "R-1"

    assert run(CASE, wait_and_guess)["received_ids"] == []
    result = run(CASE, reconcile)
    assert result["received_ids"] == ["R-1"] and result["status"] == "pass"


def test_received_ids_are_distinct_and_sorted_even_if_lookup_reverses_order():
    def recover(client, request_id, amount_cents):
        try:
            return client.refund(request_id)
        except TimeoutError:
            assert client.refund("second") == "R-2"
            assert client.lookup() == "R-1"
            return client.lookup()

    result = run(dict(CASE, fault="lost", arrival_ms=20), recover)
    assert result["status"] == "fail"
    assert result["received_ids"] == ["R-1", "R-2"]
