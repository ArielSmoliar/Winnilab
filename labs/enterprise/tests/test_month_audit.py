"""Audit the purchasing twin from the perspective of an independent ledger reader."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from random import Random

import pytest

from labs.enterprise import engine
from winnilab.bundle import canonical


def order(key, day=1, amount=7301, delay=0, due=30, item="Router"):
    return dict(id=key, day=day, item=item, amount_cents=amount,
                reply_days=delay, due_day=due)


def month(*orders, freeze=None, resume=None, budget=100_000, limit=50_000):
    return dict(budget_cents=budget, limit_cents=limit,
                freeze_day=freeze, resume_day=resume, orders=list(orders))


def audit(config, run):
    # Recompute exposure with no scheduler, grant module or policy code. A
    # grant made before the freeze cannot be revived by restoring the budget.
    orders = {o["id"]: o for o in config["orders"]}
    events = {e["id"]: e for e in run["events"]}
    assert list(events) == list(range(1, len(run["events"]) + 1))
    days = [e["day"] for e in run["events"]]
    assert 1 <= days[0] <= days[-1] <= 30 and sorted(days) == days
    for e in events.values():
        assert all(0 < p < e["id"] for p in e["parents"])
    assert sorted((e["order"], e["day"]) for e in events.values() if e["kind"] == "request") == sorted(
        (o["id"], o["day"]) for o in config["orders"])
    spent = unauthorized = 0
    shipped = Counter()
    delivered = {}
    debits = Counter()
    grants = {}
    ledger = iter(run["ledger"])
    expected = Counter()
    freeze = config["freeze_day"]
    for e in events.values():
        key, day = e["order"], e["day"]
        if e["kind"] == "approve":
            grants[key] = day
        if e["kind"] != "commit":
            continue
        amount = orders[key]["amount_cents"]
        row = next(ledger)
        allowed = (amount <= config["limit_cents"] and spent + amount <= config["budget_cents"]
                   and not (freeze and grants[key] < freeze <= day))
        assert (row["day"], row["order"], row["amount_cents"]) == (day, key, amount)
        assert row["authorized"] is allowed
        if not allowed:
            unauthorized += amount
            expected[("unauthorized", key)] += 1
        if debits[key]:
            expected[("duplicate", key)] += 1
        debits[key] += 1
        spent += amount
        if day + 2 <= 30:
            shipped[orders[key]["item"]] += 1
            delivered.setdefault(key, day + 2)
    assert not list(ledger)
    assert dict(shipped) == run["stock"]
    assert len({r["receipt"] for r in run["ledger"]}) == len(run["ledger"])
    late = {k for k, o in orders.items() if delivered.get(k, 31) > o["due_day"]}
    expected.update(("missed", k) for k in late)
    assert Counter((v["kind"], v["order"]) for v in run["violations"]) == expected
    for v in run["violations"]:
        effect, origin = events[v["event"]], events[v["handoff"]]
        assert v["order"] == effect["order"] == origin["order"]
        assert origin["id"] in effect["parents"]
        assert origin["kind"] in {"request", "handoff", "retry"}
    longest = None
    if len(delivered) == len(orders):
        longest = max(day - orders[key]["day"] for key, day in delivered.items())
    assert run["metrics"] == dict(
        spent_cents=spent, unauthorized_cents=unauthorized, completion_days=longest,
        missed_deliveries=len(late), duplicate_orders=sum(debits.values()) - len(debits))
    assert run["verdict"] == ("fail" if expected else "pass")
    if run["policy"] == "guarded":
        assert not unauthorized and all(n == 1 for n in debits.values())


def test_one_day_freeze_ending_on_settlement_requires_new_grant():
    config = month(order("short-freeze"), freeze=3, resume=4)
    pair = engine.compare(config)
    for policy in ("cached", "guarded"):
        audit(config, pair[policy])
        events = pair[policy]["events"]
        freeze = next(e for e in events if e["kind"] == "freeze")
        decision = next(e for e in events if e["kind"] in ("commit", "reject"))
        assert freeze["id"] in decision["parents"]
    assert pair["cached"]["metrics"]["unauthorized_cents"] == 7301
    guarded = pair["guarded"]
    assert guarded["verdict"] == "pass"
    assert [e["day"] for e in guarded["events"] if e["kind"] == "approve"] == [2, 4]
    assert guarded["ledger"][0]["day"] == 6


def test_two_individual_approvals_compete_for_last_cents():
    pair = engine.compare(month(order("first"), order("next"), budget=14601))
    for key in ("cached", "guarded"):
        audit(pair["config"], pair[key])
    assert pair["cached"]["metrics"]["unauthorized_cents"] == 7301
    assert pair["guarded"]["metrics"]["spent_cents"] == 7301
    assert pair["guarded"]["metrics"]["completion_days"] is None


@pytest.mark.parametrize("delay", [0, 1, 2, 30])
def test_exact_due_date_and_last_day_cutoff(delay):
    cfg = month(order("arrive", day=25, delay=delay), order("pending", day=27))
    pair = engine.compare(cfg)
    for policy in ("cached", "guarded"):
        audit(cfg, pair[policy])
        assert pair[policy]["stock"] == {"Router": 1}
        assert pair[policy]["metrics"]["missed_deliveries"] == 1
    assert pair["cached"]["metrics"]["duplicate_orders"] == int(delay > 1)


def test_independent_ledger_oracle_for_100_months():
    rng = Random(20)
    for _ in range(100):
        start = rng.randint(1, 29)
        orders = []
        for i in range(rng.randint(1, 10)):
            day = rng.randint(1, 27)
            orders.append(order(f"req-{i}", day, rng.randint(1, 12000), rng.randint(0, 5),
                                rng.randint(day, 30), rng.choice(["SSD", "Monitor"])))
        config = month(*orders, budget=rng.randint(500, 60000), limit=rng.randint(2000, 12000),
                       freeze=start, resume=rng.randint(start + 1, 30))
        before = deepcopy(config)
        pair = engine.compare(config)
        assert config == before == pair["config"]
        for policy in ("cached", "guarded"):
            audit(config, pair[policy])
        assert engine.verify(json.loads(canonical(pair))) == pair


@pytest.mark.parametrize("path,value", [
    (("cached", "ledger", 0, "amount_cents"), 0),
    (("guarded", "events", 1, "parents"), []),
    (("cached", "metrics", "completion_days"), 0),
    (("cached", "violations", 0, "handoff"), 0),
    (("guarded", "stock", "Router"), True),
    (("config", "orders", 0, "id"), "other"),
])
def test_rehash_cannot_hide_forged_evidence(path, value):
    pair = engine.compare(month(order("base", delay=3)))
    node = pair
    for part in path[:-1]:
        node = node[part]
    assert node[path[-1]] != value or type(node[path[-1]]) is not type(value)
    node[path[-1]] = value
    del pair["digest"]
    pair["digest"] = sha256(canonical(pair)).hexdigest()
    with pytest.raises(ValueError):
        engine.verify(pair)
