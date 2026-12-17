"""Independent contract checks for the archived cases and trusted handlers.

The oracle solves the two possible arrival times directly. It uses neither the
simulation scheduler nor the application catalog to derive expected outcomes.
"""
import json

import pytest

from regression.engine import run
from regression.gate import archive, check, grid, replay
from regression.handlers import HANDLERS


BASE = dict(version=1, id="refund-482", amount_cents=4800, fault="late",
            arrival_ms=370, timeout_ms=100, ttl_ms=150, deadline_ms=400)
PROBES = [("late", ms) for ms in (200, 260, 370, 560)] + [
    ("lost", 20), ("dropped", 20), ("none", 20)]
STRATEGIES = ("original", "shared", "reconcile")


def oracle(case, strategy):
    """Return send times, durable (time, send index) pairs, receipt and return time."""
    arrival = case["arrival_ms"]
    deadline = case["deadline_ms"]
    if case["fault"] == "none":
        return [0], [(arrival, 0)], "R-1", arrival
    lookup = strategy == "reconcile"
    retry = deadline if lookup else case["timeout_ms"]
    second = retry + 10
    if case["fault"] == "dropped":
        return [0, retry], [(second, 1)], "R-1", second
    if lookup and arrival <= deadline:
        return [0], [(arrival, 0)], "R-1", deadline

    # The earlier arrival creates R-1. Only an unexpired, matching key
    # collapses both arrivals. The caller receives the retry response.
    effects = sorted([(arrival, 0), (second, 1)])
    if strategy != "original" and abs(arrival - second) < case["ttl_ms"]:
        effects = effects[:1]
    receipt = "R-2" if len(effects) == 2 and arrival <= second else "R-1"
    return [0, retry], effects, receipt, second


def test_catalog_covers_exactly_the_independent_inputs():
    assert tuple(HANDLERS) == STRATEGIES
    assert list(grid()) == [
        dict(BASE, fault=fault, arrival_ms=arrival, ttl_ms=ttl)
        for fault, arrival in PROBES for ttl in (150, 300)
    ]


@pytest.mark.parametrize("fault,arrival", PROBES)
@pytest.mark.parametrize("ttl", [150, 300])
@pytest.mark.parametrize("strategy", STRATEGIES)
def test_built_in_matrix(fault, arrival, ttl, strategy):
    case = dict(BASE, fault=fault, arrival_ms=arrival, ttl_ms=ttl)
    sends, effects, receipt, returned = oracle(case, strategy)
    original = dict(case)
    report = run(case, HANDLERS[strategy])
    assert case == original
    saved = json.loads(json.dumps(archive(original, strategy), allow_nan=False))
    assert saved == {"case": case, "handler": strategy, "result": report}
    assert replay(saved) == report
    assert set(report) == {"events", "ledger", "receipt", "returned_ms", "calls",
                           "received_ids", "status", "reason"}
    assert report["received_ids"] == [receipt]
    assert report["reason"].strip()
    events = report["events"]
    assert all(set(e) == {"at_ms", "kind", "key", "receipt", "detail"} for e in events)
    assert [e["at_ms"] for e in events] == sorted(e["at_ms"] for e in events)
    requests = [e for e in events if e["kind"] == "send"]
    assert [e["at_ms"] for e in requests] == sends
    assert report["calls"] == len(sends)
    keys = [request["key"] for request in requests]
    assert keys[0] == case["id"]
    if len(keys) > 1:
        assert isinstance(keys[1], str) and keys[1]
        assert (keys[0] == keys[1]) == (strategy != "original")
    assert report["ledger"] == [
        dict(id=f"R-{n}", at_ms=when, key=keys[index], amount_cents=case["amount_cents"])
        for n, (when, index) in enumerate(effects, 1)
    ]
    assert [e["at_ms"] for e in events if e["kind"] == "commit"] == [t for t, _ in effects]
    assert [e["at_ms"] for e in events if e["kind"] == "lookup"] == (
        [case["deadline_ms"]] if strategy == "reconcile" and fault != "none" else [])
    assert [e["at_ms"] for e in events if e["kind"] == "timeout"] == (
        [] if fault == "none" else [case["timeout_ms"]])
    assert report["receipt"] == receipt and report["returned_ms"] == returned
    assert report["status"] == ("pass" if len(effects) == 1 else "fail")


@pytest.mark.parametrize("strategy,arrival,expected", [
    ("shared", 259, "pass"), ("shared", 260, "fail"),
    ("reconcile", 559, "pass"), ("reconcile", 560, "fail"),
])
def test_exclusive_expiration_after_handler_returns(strategy, arrival, expected):
    result = run(dict(BASE, arrival_ms=arrival), HANDLERS[strategy])
    assert result["returned_ms"] < arrival
    assert result["status"] == expected
    final = "reuse" if expected == "pass" else "commit"
    assert any(e["kind"] == final and e["at_ms"] == arrival for e in result["events"])


@pytest.mark.parametrize("arrival,expected_calls,returned", [(400, 1, 400), (401, 2, 410)])
def test_arrival_at_lookup_boundary(arrival, expected_calls, returned):
    result = run(dict(BASE, arrival_ms=arrival), HANDLERS["reconcile"])
    assert result["calls"] == expected_calls and result["returned_ms"] == returned
    assert result["status"] == "pass"


@pytest.mark.parametrize("receipt", [None, "R-2"])
def test_one_effect_cannot_pass_without_its_receipt(receipt):
    def discard(client, request_id, amount_cents):
        assert client.refund(request_id) == "R-1"
        return receipt

    result = check(dict(BASE, fault="none", arrival_ms=20), discard)
    assert result["received_ids"] == ["R-1"]
    assert len(result["ledger"]) == 1 and result["receipt"] == receipt
    assert result["status"] == "fail"


def test_trusted_handler_looks_up_effect_after_key_expired():
    case = dict(BASE, id="refund-pilot", amount_cents=733, fault="lost", arrival_ms=20,
                timeout_ms=60, ttl_ms=25, deadline_ms=161)

    def recover(client, request_id, amount_cents):
        assert request_id == "refund-pilot" and amount_cents == 733
        try:
            return client.refund(request_id)
        except TimeoutError:
            client.wait_until(client.deadline_ms)
            return client.lookup()

    result = check(case, recover)
    assert result["received_ids"] == ["R-1"]
    assert result["ledger"] == [dict(id="R-1", at_ms=20, key="refund-pilot", amount_cents=733)]
    assert result["receipt"] == "R-1" and result["returned_ms"] == 161
    assert result["calls"] == 1 and result["status"] == "pass"


def test_exception_after_charge_cannot_be_a_success():
    def broken(client, request_id, amount_cents):
        client.refund(request_id)
        raise RuntimeError("handler stopped before recording receipt")

    with pytest.raises(ValueError):
        run(dict(BASE, fault="none", arrival_ms=20), broken)


@pytest.mark.parametrize("fault,arrival,wait", [
    ("late", 370, False),  # Handler returns before the refund exists.
    ("late", 370, True),   # Handler waits for the effect but never reads it.
    ("lost", 20, False),   # Effect existed before timeout. Reply never arrived.
])
def test_a_correct_guess_is_not_a_receipt(fault, arrival, wait):
    def guess(client, request_id, amount_cents):
        try:
            return client.refund(request_id)
        except TimeoutError:
            if wait:
                client.wait_until(client.deadline_ms)
            return "R-1"

    result = check(dict(BASE, fault=fault, arrival_ms=arrival), guess)
    assert len(result["ledger"]) == 1
    assert result["ledger"][0]["id"] == result["receipt"] == "R-1"
    assert result["received_ids"] == []
    assert result["status"] == "fail"


def test_read_and_reuse_do_not_inflate_observed_receipts():
    def recover(client, request_id, amount_cents):
        try:
            return client.refund(request_id)
        except TimeoutError:
            assert client.lookup() is None
            client.wait_until(client.deadline_ms)
            assert client.lookup() == "R-1"
            return client.refund(request_id)

    result = check(BASE.copy(), recover)
    assert result["status"] == "pass"
    assert result["received_ids"] == ["R-1"]
    assert result["calls"] == 2
