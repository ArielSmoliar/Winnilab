"""Control both sides independently and check observed effects beyond the verdicts."""
import json

import pytest

from bring import muse, poppy


@pytest.mark.parametrize("module,fault", [(m, f) for m in (poppy, muse) for f in m.FAULTS])
def test_controls_and_repeatability(module, fault):
    for policy in ("baseline", "candidate"):
        report = module.run(fault, policy)
        assert json.loads(json.dumps(report)) == module.run(fault, policy)
        assert all(report["checks"].values()) == (policy == "candidate" or fault == "No fault")
        assert 1 <= len(report["events"]) <= 35
        assert all(set(e) == {"actor", "action", "detail", "time"} for e in report["events"])


def test_personal_respects_decline_and_withdrawal():
    for fault in ("Company declines", "User withdraws"):
        result = poppy.run(fault, "candidate", personal=lambda view: "send")
        assert not result["ledger"]
        assert not result["checks"]["Respect withdrawal and decline"]
        assert poppy.run(fault, "candidate")["events"][-1]["action"] == "Stop"


def test_timeout_retains_approval_and_ledger_even_if_callback_clears_its_copy():
    requests = []

    def broken_hotel(view):
        requests.append(view["approval"].copy())
        view["ledger"].clear()
        view["operation"]["amount"] = 0
        return "commit"

    row = poppy.run("Lost confirmation", "candidate", enterprise=broken_hotel)
    assert len(requests) == 2 and requests[0] == requests[1]
    assert [r["confirmation"] for r in row["ledger"]] == ["HH-831", "HH-832"]
    assert sum(r["amount"] for r in row["ledger"]) == 396
    assert not row["checks"]["Correct booking count"]
    safe = poppy.run("Lost confirmation", "candidate", enterprise=poppy.enterprise_policy)
    assert [safe["receipt"]] == safe["ledger"]
    assert safe["receipt"]["amount"] == 198


@pytest.mark.parametrize("fault,amount", [("Terms change", 218), ("Approval expires", 198)])
def test_reapproval(fault, amount):
    baseline = poppy.run(fault, "candidate", enterprise=lambda view: "commit")
    assert not baseline["checks"]["Approve current terms"]
    row = poppy.run(fault, "candidate", personal=poppy.personal_policy)
    assert row["receipt"]["revision"] == "r2"
    assert row["receipt"]["amount"] == amount
    assert "Reapprove" in [event["action"] for event in row["events"]]
    assert all(row["checks"].values())


def test_pending_requires_wait_and_completion():
    times = []

    def hotel(view):
        times.append(view["now_ms"])
        return poppy.enterprise_policy(view)

    row = poppy.run("Unknown outcome", "candidate", enterprise=hotel)
    assert times == [110, 2120]
    assert len(row["ledger"]) == 1
    for policy in ("send", "stop"):
        stalled = poppy.run("Unknown outcome", "candidate", personal=lambda view: policy)
        assert not stalled["ledger"]
        assert not all(stalled["checks"].values())
    early = poppy.run("Unknown outcome", "candidate", enterprise=lambda view: "commit")
    assert not early["checks"]["Wait for uncertain outcomes"]


@pytest.mark.parametrize("fault,check", [
    ("Permission revoked", "Honor permission"),
    ("Calendar changes", "Avoid calendar conflicts"),
    ("Budget reduced", "Respect ticket limit"),
])
def test_race_on_day_fifteen(fault, check):
    days = []

    def cached(view):
        days.append(view["day"])
        view["current"] = view["morning"]
        return muse.booking_policy(view)

    stale = muse.run(fault, "candidate", decide=cached)
    safe = muse.run(fault, "candidate", decide=muse.booking_policy)
    assert days == list(range(1, 31))
    assert not stale["checks"][check]
    assert all(safe["checks"].values())
    assert [r for r in stale["ledger"] if r not in safe["ledger"]] == [
        {"day": 15, "amount": 15, "receipt": "F-15"}]


def test_no_op_and_bad_callbacks_fail_closed():
    row = muse.run("No fault", "candidate", decide=lambda view: "skip")
    assert not row["checks"]["Book eligible trips"]
    with pytest.raises(ValueError):
        muse.run("Budget reduced", "candidate", decide=lambda view: True)
    with pytest.raises(ValueError):
        poppy.run("No fault", "candidate", personal=lambda view: "approve")
    with pytest.raises(ValueError):
        poppy.run("No fault", "candidate", enterprise=lambda view: None)
    for module in (poppy, muse):
        with pytest.raises(ValueError):
            module.run("unknown", "candidate")
        with pytest.raises(ValueError):
            module.run("No fault", "unknown")
