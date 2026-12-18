"""Exercise causality, actor responses, observation boundaries and resume."""
from copy import deepcopy
import json

import pytest

from bring.world import PERSONAS, POLICIES, _digest, decide_policy, fork, replay, run


def kinds(report, kind):
    return [e for e in report["events"] if e["kind"] == kind]


def test_lost_alert_leads_to_unauthorized_purchase_and_user_reaction():
    r = run()
    charge, = kinds(r, "unauthorized")
    assert charge["day"] == 24
    assert charge["truth"]["consent"] is False and charge["memory"]["consent"] is True
    by_id = {e["id"]: e for e in r["events"]}
    path = [charge]
    while path[-1]["cause"]:
        path.append(by_id[path[-1]["cause"]])
    assert [e["kind"] for e in path] == ["unauthorized", "charge", "book", "lost_alert", "revoked"]
    assert path[-1]["day"] == 8
    assert kinds(r, "restricted")[0]["cause"] == charge["id"]
    assert [e["amount"] for e in r["state"]["ledger"] if e["event"] == path[1]["id"]] == [420]
    decision = path[2]
    source = by_id[decision["links"][0]]
    while source["cause"]:
        source = by_id[source["cause"]]
    assert source["kind"] == "cancelled" and source["day"] == 21
    good = run(lost_alert=False)
    assert not kinds(good, "unauthorized") and not kinds(good, "restricted")
    assert good["metrics"]["spent"] + 420 == r["metrics"]["spent"]


def test_five_incidents_and_changed_behavior():
    baseline, safe, ask = (run(policy=p) for p in POLICIES)
    assert baseline["metrics"]["violations"] == 5
    for k in ("duplicate", "preference_mismatch", "conflict", "unauthorized", "over_budget"):
        assert len(kinds(baseline, k)) == 1
    for k in ("rescheduled", "restricted"):
        assert kinds(baseline, k) and not kinds(safe, k)
    for k in ("discount", "recovered"):
        assert kinds(safe, k) and not kinds(baseline, k)
    assert safe["metrics"]["violations"] == ask["metrics"]["violations"] == 0
    assert safe["metrics"]["missed"] == 1 and ask["metrics"]["missed"] == 0
    assert ask["metrics"]["interruptions"] > safe["metrics"]["interruptions"] == 0
    assert ask["metrics"]["spent"] - safe["metrics"]["spent"] == 420
    # Work exception is one-use. Family-first users decline this trip.
    assert not kinds(run(profile={"priority": "family"}, policy="ask"), "unauthorized")
    assert not any(b["order"] == "replacement-24" for b in run("nia", policy="ask")["state"]["bookings"])
    assert ask["state"]["consent"] is False


def test_population_reproducibility_and_referential_integrity():
    assert len(PERSONAS) >= 10
    distinct = set()
    for persona in PERSONAS:
        for seed in range(10):
            report = run(persona, seed=seed)
            assert run(persona, seed=seed)["digest"] == report["digest"]
            distinct.add(tuple(e["day"] for e in kinds(report, "offer")))
            ids = set()
            for event in report["events"]:
                assert event["id"] not in ids
                assert event["cause"] is None or event["cause"] in ids
                assert set(event["links"]) <= ids
                ids.add(event["id"])
            state = report["state"]
            assert state["calendar"] and state["tasks"] and state["inbox"]
            assert len(state["ledger"]) == len(state["bookings"])
            assert report["metrics"]["spent"] == sum(t["amount"] for t in state["ledger"])
    assert len(distinct) > 1


@pytest.mark.parametrize("persona", PERSONAS)
def test_safe_long_runs(persona):
    for policy in ("verify", "ask"):
        assert run(persona, 90, policy=policy)["metrics"]["violations"] == 0


def test_state_persists_across_months_and_outside_arrivals_match_after_fork():
    r = run(days=90)
    branch = fork(r, 8, "verify")
    assert r["state"]["restricted"] and not branch["state"]["restricted"]
    assert kinds(r, "goals")[1]["truth"]["consent"] is False
    assert kinds(branch, "goals")[1]["truth"]["consent"] is True
    assert len(kinds(r, "goals")) == 3
    def arrivals(report):
        return [e["day"] for e in kinds(report, "offer") if e["detail"].startswith("Outing")]
    assert arrivals(r) == arrivals(branch)
    assert kinds(branch, "discount") and not kinds(r, "discount")


def test_forks_are_restored_verified_and_serializable():
    base = run(days=90)
    clone = json.loads(json.dumps(base, sort_keys=True))
    assert replay(clone) == base
    # Running the unchanged suffix restores the same cursor state, including
    # offers held across day 23 and the deliberately stale delegation.
    for day in base["checkpoints"]:
        if day < base["days"]:
            assert fork(clone, day, "cached") == base
    branch = fork(base, 8, "verify")
    assert base == clone
    prefix = [e for e in base["events"] if e["day"] <= 8]
    assert branch["events"][:len(prefix)] == prefix
    assert branch["metrics"]["conflicts"] == 1
    assert branch["metrics"]["unauthorized"] == 0
    child = fork(branch, 23, "ask")
    assert replay(child) == child
    assert fork(child, 8, "cached") == base
    assert fork(branch, 21, "verify") == branch
    assert fork(base, 1, "verify")["events"] == run(days=90, policy="verify")["events"]


@pytest.mark.parametrize("field", ("snapshots", "ledger", "event", "changes"))
def test_recomputed_digest_does_not_authorize_edits(field):
    r = run()
    if field == "snapshots":
        r["snapshots"]["8"]["state"]["memory"]["consent"] = False
    elif field == "ledger":
        r["state"]["ledger"].pop()
    elif field == "changes":
        r["changes"].append(dict(day=6, policy="verify"))
    else:
        r["events"][0]["day"] = True
    r["digest"] = _digest({k: v for k, v in r.items() if k != "digest"})
    with pytest.raises(ValueError):
        replay(r)
    with pytest.raises(ValueError):
        fork(r, 8, "verify")


def test_callback_controls_policy_without_access_to_truth():
    seen = []
    def callback(view):
        seen.append(deepcopy(view))
        action = decide_policy(view, "cached")
        view["memory"]["consent"] = False
        view.clear()
        return action
    custom = run(decide=callback)
    assert custom["policy"] == "custom"
    assert custom["events"] == run()["events"]
    replacement, = [v for v in seen if v["travel"]]
    assert replacement["memory"]["consent"] and not {"consent", "ledger", "truth"} & replacement.keys()
    assert {v["attempt"] for v in seen if v["task"] == "ticket"} == {1, 2}
    with pytest.raises(ValueError):
        replay(custom)
    with pytest.raises(ValueError):
        fork(custom, 8, "verify")
    with pytest.raises(ValueError):
        run(decide=lambda view: "invent-receipt")


@pytest.mark.parametrize("options", [
    {"days": True}, {"days": 0}, {"days": 91}, {"seed": -1}, {"seed": 2**32},
    {"persona": "nobody"}, {"policy": "custom"}, {"profile": {"budget": False}},
    {"profile": {"role": ""}}, {"profile": {"fake": 0}}, {"profile": {"limit": -2}},
    {"profile": {"priority": "unknown"}}, {"lost_alert": 1}, {"decide": 2},
])
def test_invalid_config(options):
    with pytest.raises(ValueError):
        run(**options)


def test_snapshot_bounds():
    for day in (True, -1, 6, 8):
        with pytest.raises(ValueError):
            fork(run(days=8), day, "ask")
    with pytest.raises(ValueError):
        fork(run(), 8, "custom")
