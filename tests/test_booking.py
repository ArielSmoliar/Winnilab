from pathlib import Path

import pytest

from winnilab import booking, bundle

EXAMPLE = Path(__file__).parents[1] / "examples/booking/scenario.json"


def simulate(**patch):
    return booking.run(bundle.load_scenario(EXAMPLE) | patch)


@pytest.mark.parametrize("policy", ["local", "shared"])
@pytest.mark.parametrize("fault", ["none", "before", "after"])
def test_crash_matrix(policy, fault):
    result = simulate(policy=policy, fault=fault)
    events = result["events"]
    state = result["initial_state"].copy()
    for row in events:
        state.update(row["changes"])
        if row["operation"] == "process.exit":
            assert state["receipt"] is None and state["worker"] is None
            assert len(state["rooms"]) == int(fault == "after")

    def rows(action):
        return [e for e in events if e["operation"] == action]

    calls = rows("commit")
    duplicate = policy == "local" and fault == "after"
    assert len(calls) == len(rows("reserve.send")) == 1 + (fault == "after")
    assert len(state["rooms"]) == 1 + duplicate
    assert all(room["price_cents"] == 19800 for room in state["rooms"])
    assert len(rows("receipt.save")) == 1
    assert state["receipt"] == calls[-1]["output"]["id"] == ("HH-832" if duplicate else "HH-831")
    assert result["checks"]["status"] == ("fail" if duplicate else "pass")
    assert len(rows("process.exit")) == len(rows("recovery.start")) == int(fault != "none")
    assert state["fault_fired"] is (fault != "none")
    if fault != "none":
        assert rows("recovery.start")[0]["at_ms"] - rows("process.exit")[0]["at_ms"] == 2000
        assert rows("receipt.save")[0]["component"] == "Backup agent"
    if fault == "before":
        assert rows("reserve.send")[0]["component"] == "Backup agent"
    if policy == "shared":
        assert all(call["output"]["id"] == "HH-831" for call in calls)


def test_incident_and_causal_links():
    rows = simulate()["events"]
    assert len(rows) == 32
    assert rows[4]["operation"] == "watch.create"
    assert rows[4]["input"]["key"] == "trip-482"
    assert rows[4]["output"]["key"] is None
    assert rows[13]["operation"] == "watch.sync"
    assert rows[13]["parents"] == [5]
    assert rows[23]["input"]["day"] == 21
    assert rows[24]["parents"] == [24, 5]
    assert rows[24]["output"]["key"] == "worker-A"
    assert rows[28]["output"]["key"] == "worker-B"
    assert rows[31]["output"]["rooms_held"] == 2
    shared = simulate(policy="shared")["events"]
    assert rows[:4] == shared[:4]
    assert rows[4]["input"] == shared[4]["input"]
    assert [e["logical_id"] for e in rows] == [e["logical_id"] for e in shared]


def test_missed_fault_and_early_qualifying_quote():
    assert simulate(rates_cents=[26000] * 45)["checks"]["status"] == "inconclusive"
    early = simulate(rates_cents=[26000] * 3 + [22000, 18000], policy="shared")
    assert early["checks"]["status"] == "pass"
    assert early["events"][-3]["output"]["price_cents"] == 22000


def test_check_requires_both_price_and_receipt():
    room = {"price_cents": 19800, "id": "HH-831"}
    state = {"rooms": [room], "receipt": "HH-832"}
    assert booking._check(state, 19800, "none")["status"] == "fail"
    assert booking._check(dict(state, receipt="HH-831"), 22000, "none")["status"] == "fail"
