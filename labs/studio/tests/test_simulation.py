"""Independent boundary checks for the finite reservation experiment."""
from collections import Counter
from itertools import product
import json

import pytest

from winnilab_studio.simulation import DELAYS, FAULTS, POLICIES, SERVICES, TTLS, simulate


def times(run, operation):
    return [event["at_ms"] for event in run["events"] if event["operation"] == operation]


@pytest.mark.parametrize("policy", POLICIES)
def test_normal_and_lost_request(policy):
    normal = simulate("ferry", "none", 350, 100, policy)
    assert normal["calls"] == 1 and normal["elapsed"] == 20
    assert times(normal, "commit") == [10]
    assert times(normal, "timeout") == []
    lost = simulate("workshop", "request", 50, 500, policy)
    assert times(lost, "timeout") == [100]
    assert times(lost, "reserve.send") == [0, 170 if policy == "reconcile" else 150]
    assert lost["calls"] == (2 if policy == "reconcile" else 1)
    assert lost["receipt"] == "W-01" and lost["status"] == "pass"
    assert lost["ledger"] == [{"id": "W-01", "key": "k-28" if policy == "local" else "k-17"}]


@pytest.mark.parametrize("delay,ttl", [(0, 100), (50, 150), (150, 250)])
def test_expiry_at_exact_age_preserves_inventory(delay, ttl):
    ferry = simulate("ferry", "reply", delay, ttl, "shared")
    assert times(ferry, "cache.expired") == [10 + ttl]
    assert times(ferry, "commit") == [10, 10 + ttl]
    assert ferry["ledger"] == [{"id": "2A", "key": "k-17"}, {"id": "2B", "key": "k-17"}]
    assert ferry["receipt"] == "2B" and ferry["failure"] == "duplicate"
    full = simulate("workshop", "reply", delay, ttl, "shared")
    assert full["held"] == 1 and full["receipt"] is None
    assert full["failure"] == "missing_receipt"
    assert times(full, "unavailable") == [10 + ttl]
    assert times(full, "receipt.save") == []


def test_unexpired_hit_and_durable_recovery_after_expiry():
    hit = simulate("workshop", "reply", 0, 150, "shared")
    assert times(hit, "cache.hit") == [110]
    assert hit["receipt"] == "W-01" and hit["held"] == 1
    recovery = simulate("workshop", "reply", 350, 100, "reconcile")
    assert times(recovery, "reserve.send") == [0]
    assert times(recovery, "lookup.send") == [450]
    assert times(recovery, "lookup.hit") == times(recovery, "receipt.save") == [470]
    assert recovery["calls"] == 2 and recovery["elapsed"] == 470
    assert recovery["status"] == "pass"


def test_late_original_can_duplicate_after_caller_finished():
    run = simulate("ferry", "late", 0, 100, "reconcile")
    assert times(run, "lookup.miss") == [120]
    assert times(run, "commit") == [130, 370]
    assert times(run, "receipt.save") == [140]
    assert times(run, "request.late") == times(run, "cache.expired") == [370]
    assert times(run, "reply.ignored") == [380]
    assert run["elapsed"] == 380 and run["calls"] == 3
    assert run["receipt"] == "2A" and run["failure"] == "duplicate"
    # The retry's key is 240 ms old at original arrival.
    safe = simulate("ferry", "late", 0, 250, "reconcile")
    assert times(safe, "cache.hit") == [370]
    assert safe["held"] == 1 and safe["status"] == "pass"


def test_original_reply_is_ignored_even_before_recovery():
    run = simulate("workshop", "late", 350, 500, "local")
    assert times(run, "reply.ignored") == [380]
    assert times(run, "reserve.send") == [0, 450]
    assert times(run, "unavailable") == [460]
    assert run["elapsed"] == 470 and run["failure"] == "missing_receipt"
    fixed = simulate("workshop", "late", 350, 500, "reconcile")
    assert times(fixed, "lookup.hit") == [470]
    assert fixed["receipt"] == "W-01" and fixed["calls"] == 2


def test_complete_grid_is_repeatable_and_checks_effects_independently():
    counts = Counter()
    for case in product(SERVICES, FAULTS, DELAYS, TTLS, POLICIES):
        run = simulate(*case)
        assert json.loads(json.dumps(run)) == simulate(*case)
        assert run["held"] == len(run["ledger"])
        expected = run["held"] == 1 and run["ledger"][0]["id"] == run["receipt"]
        assert run["status"] == ("pass" if expected else "fail")
        assert run["events"][-1]["at_ms"] == run["elapsed"]
        assert [e["id"] for e in run["events"]] == list(range(1, len(run["events"]) + 1))
        counts[run["policy"], run["failure"]] += 1
    assert counts == {("local", None): 76, ("local", "duplicate"): 32, ("local", "missing_receipt"): 20,
                      ("shared", None): 104, ("shared", "duplicate"): 15, ("shared", "missing_receipt"): 9,
                      ("reconcile", None): 124, ("reconcile", "duplicate"): 4}


@pytest.mark.parametrize("field,value", [
    ("service", "unknown"), ("fault", "after"), ("policy", "other"),
    ("delay", False), ("delay", 50.0), ("delay", -1), ("delay", "0"),
    ("ttl", 500.0), ("ttl", 0), ("ttl", []), ("service", None),
])
def test_reject_off_grid(field, value):
    case = dict(service="ferry", fault="reply", policy="shared", delay=0, ttl=100)
    case[field] = value
    with pytest.raises(ValueError, match=field):
        simulate(**case)
