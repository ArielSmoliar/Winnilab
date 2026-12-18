from copy import deepcopy
import json

import pytest

from labs.enterprise import procurement as lab
from labs.enterprise import engine
from winnilab import bundle


@pytest.fixture(scope="module")
def cases():
    return {case["id"]: case for case in lab.examples()["cases"]}


# Total cents, unauthorized cents, duplicates, missed deadlines, longest turnaround.
EXPECTED = {
    "control":   [(110000, 0, 0, 0, 5), (110000, 0, 0, 0, 5)],
    "tied":      [(110000, 50000, 0, 0, 5), (60000, 0, 0, 1, None)],
    "reversed":  [(110000, 60000, 0, 0, 5), (50000, 0, 0, 1, None)],
    "expiry":    [(60000, 60000, 0, 0, 5), (0, 0, 0, 1, None)],
    "freeze":    [(60000, 60000, 0, 0, 5), (60000, 0, 0, 1, 7)],
    "reduction": [(60000, 60000, 0, 0, 5), (0, 0, 0, 1, None)],
    "delay":     [(120000, 0, 1, 0, 5), (60000, 0, 0, 0, 5)],
    "combined":  [(200000, 200000, 1, 0, 5), (60000, 0, 0, 3, None)],
}


@pytest.mark.parametrize("key", EXPECTED)
def test_reconcile_charges_against_grants_orders_and_shipments(cases, key):
    case = cases[key]
    config = case["config"]
    orders = {o["id"]: o for o in config["orders"]}
    for policy, expected in zip(("cached", "guarded"), EXPECTED[key], strict=True):
        run = case[policy]
        metrics = run["metrics"]
        assert (metrics["spent_cents"], metrics["unauthorized_cents"], metrics["duplicate_orders"],
                metrics["missed_deliveries"], metrics["completion_days"]) == expected
        events = {e["id"]: e for e in run["events"]}
        for event in events.values():
            assert config["identities"][event["actor_id"]] == event["actor"]
            assert all(p < event["id"] for p in event["parents"])
        receipts, keys = set(), set()
        spent = 0
        for charge in run["ledger"]:
            order = orders[charge["order"]]
            grant_row = run["grants"][charge["grant_id"]]
            grant = grant_row["grant"]
            assert grant_row["order"] == order["id"]
            assert events[grant_row["event"]]["kind"] == "approve"
            assert grant["holder"] == order["buyer_id"] and grant["issuer"] == config["finance_id"]
            assert grant["scope"] == order["item"]
            assert grant["expires_ms"] == grant["issued_ms"] + order["ttl_days"] * lab.DAY
            commit = events[charge["commit_event"]]
            assert commit["kind"] == "commit" and commit["order"] == order["id"]
            assert commit["grant_id"] == grant["id"] and commit["day"] == charge["day"]
            assert charge["amount_cents"] == order["amount_cents"]
            assert charge["receipt"] not in receipts and charge["retry_key"] not in keys
            keys.add(charge["retry_key"])
            receipts.add(charge["receipt"])
            deliveries = [e for e in events.values() if e["kind"] == "delivery"
                          and e["receipt"] == charge["receipt"]]
            assert len(deliveries) == 1
            assert deliveries[0]["parents"] == [commit["id"]]
            assert charge["shipment"] == "delivered"
            assert deliveries[0]["day"] == charge["delivery_day"] == charge["day"] + 2
            cut = config["reduction"]
            budget = cut if cut and cut["day"] <= charge["day"] else config
            spent += charge["amount_cents"]
            assert charge["budget_cents"] == budget["budget_cents"]
            at = commit["at_ms"]
            valid = (grant["issued_ms"] <= at < grant["expires_ms"]
                     and (grant["revoked_ms"] is None or at < grant["revoked_ms"])
                     and spent <= budget["budget_cents"])
            assert charge["authorized"] == valid
            if policy == "guarded":
                assert valid and charge["retry_key"] == order["id"]
        assert spent == metrics["spent_cents"]


@pytest.mark.parametrize("key,first", [("tied", "PO-A"), ("reversed", "PO-B")])
def test_same_time_serializes_in_submission_order(cases, key, first):
    case = cases[key]
    config = case["config"]
    assert lab.compare(config)["guarded"] == case["guarded"]
    assert [r["order"] for r in case["guarded"]["ledger"]] == [first]
    for policy in lab.POLICIES:
        decisions = [e for e in case[policy]["events"] if e["kind"] in ("commit", "reject")]
        assert [e["order"] for e in decisions] == [o["id"] for o in config["orders"]]
        assert decisions[0]["at_ms"] == decisions[1]["at_ms"]


def test_fault_boundaries(cases):
    expiry = cases["expiry"]["cached"]
    commit = next(e for e in expiry["events"] if e["kind"] == "commit")
    assert commit["at_ms"] == expiry["grants"]["G-1"]["grant"]["expires_ms"]
    freeze = cases["freeze"]["guarded"]
    assert freeze["grants"]["G-1"]["grant"]["revoked_ms"] == 2 * lab.DAY
    assert freeze["ledger"][0]["grant_id"] == "G-2"
    assert freeze["ledger"][0]["delivery_day"] == 8
    assert cases["freeze"]["cached"]["ledger"][0]["delivery_day"] == 6
    delay = cases["delay"]
    original, retry = delay["cached"]["ledger"]
    assert retry["retry_key"] == original["retry_key"] + ":retry"
    assert original["day"] < retry["day"] < original["reply_day"]
    assert any(e["kind"] == "reuse" for e in delay["guarded"]["events"])
    assert [r["reason"] for r in cases["combined"]["cached"]["ledger"]] == [
        "revoked", "revoked", "expired", "budget exhausted"]


def test_pending_delivery_and_confirmation_after_horizon(cases):
    config = deepcopy(cases["delay"]["config"])
    config["orders"][0].update(day=27, due_day=30)
    charge, = lab.compare(config)["guarded"]["ledger"]
    assert charge["day"] == 30 and charge["shipment"] == "pending"
    assert charge["delivery_day"] is None and charge["reply_day"] is None


@pytest.mark.parametrize("change", [
    {"finance_id": "service-999"}, {"supplier_id": "service-1"}, {"identities": {"service-1": "Admin"}},
    {"freeze_day": 5, "resume_day": 5}, {"budget_cents": True}, {"limit_cents": 0},
    {"reduction": {"day": 31, "budget_cents": 1}}, {"reduction": {"day": 2, "budget_cents": 120000}},
])
def test_reject_invalid_services_or_schedule(cases, change):
    with pytest.raises(ValueError):
        lab.compare(cases["control"]["config"] | change)


@pytest.mark.parametrize("change", [
    {"buyer_id": "service-5"}, {"requester_id": "service-999"}, {"ttl_days": 0},
    {"ttl_days": True}, {"reply_days": -1}, {"amount_cents": -10}, {"day": 8, "due_day": 7},
])
def test_reject_invalid_order(cases, change):
    config = deepcopy(cases["control"]["config"])
    config["orders"][0].update(change)
    with pytest.raises(ValueError):
        lab.compare(config)


def test_cli_and_m20_compatibility(capsys):
    assert lab.main(["matrix", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report == lab.examples()
    assert {r["id"] for r in report["cases"]} == EXPECTED.keys()
    assert lab.main(["run", str(lab.WORKLOAD), "--case", "combined"]) == 0
    assert "combined guarded 60000 0 0 3 None" in capsys.readouterr().out
    assert lab.main(["matrix", "--case", "unknown"]) == 2
    old = engine.examples()
    assert bundle.canonical(old) == engine.DATA.read_bytes()
    assert old["cases"][0]["guarded"]["metrics"]["missed_deliveries"] == 1
    assert old["cases"][0]["guarded"]["verdict"] == "fail"
