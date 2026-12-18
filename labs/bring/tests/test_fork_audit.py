"""Independent M14 acceptance cases, separate from the shipped demo inputs."""
from copy import deepcopy
from hashlib import sha256
import json

import pytest

from winnilab.bundle import canonical


def sales():
    """A mixed basket. The refund-like loss affects only the second purchase."""
    tools = {
        "issue": dict(description="Issue badges", effect="debit",
                      args=dict(key="basket", item="edition", quantity="people"),
                      reply=dict(ticket_id="receipt", remaining="remaining")),
        "check": dict(description="Find a ticket", effect="lookup",
                      args=dict(key="basket"), reply=dict(existing="receipt", state="status")),
    }
    return dict(
        service=dict(state={"speaker": 3, "guest": 6}, tools=tools),
        write="issue", read="check",
        orders=[dict(key="VIP-7", item="speaker", qty=1, policy="retry"),
                dict(key="team-9", item="guest", qty=2, policy="retry"),
                dict(key="team-10", item="guest", qty=1, policy="retry")],
        fault=dict(operation="issue", attempt=2, kind="lost_reply"), recording=None)


def correction(case, policy):
    other = deepcopy(case)
    other["orders"][1]["policy"] = policy
    return other


@pytest.mark.parametrize("fault,operation", [("lost_reply", "issue"), ("stale_read", "check")])
def test_fork_before_and_after_stale_observation(fault, operation):
    from bring.forking import fork, run, verify

    case = sales()
    case["fault"].update(operation=operation, kind=fault)
    parent = run(case)
    frozen = canonical(parent)
    assert parent["receipts"] == ["R-1", "R-3", "R-4"]
    assert parent["state"] == {"speaker": 2, "guest": 1}
    assert parent["verdict"] == "fail"
    fresh = run(correction(case, "recover"))
    assert fresh["verdict"] == "pass" and fresh["state"] == {"speaker": 2, "guest": 3}
    assert fresh["receipts"] == ["R-1", "R-2", "R-3"]
    for phase in ("sent", "checked"):
        checkpoint = f"team-9:{phase}"
        snap = parent["checkpoints"][checkpoint]
        assert snap["service"]["attempts"] == {"issue": 2, "check": 1 if phase == "sent" else 2}
        assert snap["service"]["fired"] is (fault == "lost_reply" or phase == "checked")
        saved = json.loads(frozen)
        assert canonical(fork(saved, checkpoint, "retry")) == frozen
        child = fork(saved, checkpoint, "recover")
        assert verify(child) == fresh == child
        assert child["checkpoints"][checkpoint] == snap
        # A child must retain enough state to restore an earlier policy.
        assert canonical(fork(child, checkpoint, "retry")) == frozen
        child["case"]["service"]["state"].clear()
        child["checkpoints"][checkpoint]["agent"].clear()
        child["ledger"].clear()
        assert canonical(saved) == canonical(parent) == frozen


def test_no_unearned_receipt_or_false_positive_after_stockout():
    from bring.forking import fork, run

    case = sales()
    # Just enough stock to serve both. The duplicate request itself is declined.
    case["service"]["state"]["guest"] = 3
    parent = run(case)
    assert parent["state"]["guest"] == 0 and len(parent["ledger"]) == 3
    assert parent["receipts"][1] is None
    assert parent["verdict"] == "fail"
    assert fork(parent, "team-9:checked", "recover")["verdict"] == "pass"
    assert fork(parent, "team-9:checked", "stop")["verdict"] == "fail"


def test_custom_callback_only_sees_the_pending_decision_and_cannot_edit_history():
    from bring.forking import fork, run, verify

    views = []

    def choose(view):
        views.append(deepcopy(view))
        action = "recover" if view["lookup"] and not view["first"] else "stop"
        view["receipts"].append("invented")
        view["order"]["qty"] = 100
        return action

    registry = {"choose": choose}
    parent = run(sales())
    child = fork(parent, "team-9:sent", "choose", policies=registry)
    assert child["verdict"] == "pass"
    assert child == run(correction(sales(), "choose"), policies=registry)
    assert views and all(v["receipts"] == ["R-1"] and v["lookup"] == "R-2" for v in views)
    assert all("service" not in v and "ledger" not in v for v in views)
    assert child["receipts"] == ["R-1", "R-2", "R-3"]
    assert verify(child, policies=registry) == child
    with pytest.raises(ValueError):
        verify(child)
    with pytest.raises(ValueError):
        verify(child, policies={"choose": lambda view: "retry"})
    with pytest.raises(ValueError):
        fork(parent, "team-9:sent", "choose", policies={"choose": lambda view: "invent"})


@pytest.mark.parametrize("field", ["agent", "service", "counter", "op", "checkpoint", "type"])
def test_rehash_cannot_hide_edited_prefix(field):
    from bring.forking import fork, run, verify

    report = run(sales())
    snap = report["checkpoints"]["team-9:checked"]
    if field == "agent":
        snap["agent"]["receipts"][0] = "R-999"
    elif field == "service":
        snap["service"]["ledger"][0]["quantity"] += 1
    elif field == "counter":
        snap["service"]["attempts"]["issue"] -= 1
    elif field == "op":
        report["operations"][0]["id"] = "wrong:send"
    elif field == "checkpoint":
        report["checkpoints"]["VIP-7:forged"] = deepcopy(snap)
    else:
        # Python equality alone treats 1 and True as equal.
        snap["agent"]["index"] = True
    del report["digest"]
    report["digest"] = sha256(canonical(report)).hexdigest()
    with pytest.raises(ValueError):
        verify(report)
    with pytest.raises(ValueError):
        fork(report, "team-9:checked", "recover")


def test_recorded_summary_refuses_all_changed_fields_including_downstream_order():
    from bring.forking import fork, run, verify

    case = sales()
    case["recording"] = {
        "call": {"operation": "model.summary", "request": {"receipts": ["R-1", "R-3", "R-4"]}},
        "response": "Synthetic cover note.",
    }
    parent = run(case)
    assert parent["response"] == "Synthetic cover note."
    child = fork(parent, "team-9:sent", "recover")
    assert child["verdict"] == "stopped" and child["response"] is None
    assert child["mismatches"] == ["request.receipts[1]", "request.receipts[2]"]
    assert child["operations"][-1]["id"] == "model:summary"
    assert child["operations"][-1]["response"] is None
    assert child == verify(child) == run(correction(case, "recover"))
    # Restoring the original policy makes the exact recorded request valid again.
    assert fork(child, "team-9:checked", "retry") == parent


@pytest.mark.parametrize("invalid", ["VIP-7:finish", "team-9", "team-9:sent ", "no:checked", ""])
def test_only_named_checkpoints_may_restore(invalid):
    from bring.forking import fork, run

    with pytest.raises(ValueError):
        fork(run(sales()), invalid, "recover")


@pytest.mark.parametrize("stage,remaining", [
    ("sent", [("check", "team-9"), ("issue", "team-10"), ("check", "team-10")]),
    ("checked", [("issue", "team-10"), ("check", "team-10")]),
])
def test_replay_validates_parent_once_but_restored_service_runs_only_suffix(
        stage, remaining, monkeypatch):
    from bring.forking import fork, run
    from bring.inventory import Inventory

    parent = run(sales())
    expected = run(correction(sales(), "recover"))
    calls = {}
    invoke = Inventory.invoke

    def count(service, name, args):
        calls.setdefault(service, []).append((name, args["basket"]))
        return invoke(service, name, args)

    monkeypatch.setattr(Inventory, "invoke", count)
    assert fork(parent, "team-9:" + stage, "recover") == expected
    validation, branch = calls.values()
    assert len(validation) == 7
    assert branch == remaining


def test_user_policy_can_carry_memory_through_two_orders_and_fork():
    from bring.forking import fork, run, verify

    def remember(view):
        history = view["memory"].get("issued", [])
        history.append(view["order"]["key"])
        return {"memory": {"issued": history}, "decision": "recover"}

    case = sales()
    for order in case["orders"]:
        order["policy"] = "remember"
    registry = {"remember": remember}
    parent = run(case, policies=registry)
    loaded = json.loads(canonical(parent))
    child = fork(loaded, "team-9:sent", "retry", policies=registry)
    assert child == run(correction(case, "retry"), policies=registry)
    assert verify(parent, policies=registry) == parent
    assert loaded == parent
    assert parent["checkpoints"]["team-10:checked"]["agent"]["memory"] == {
        "issued": ["VIP-7", "team-9"]}
    assert child["checkpoints"]["team-10:checked"]["agent"]["memory"] == {
        "issued": ["VIP-7"]}
    assert fork(child, "team-9:checked", "remember", policies=registry) == parent


def test_alignment_tracks_extra_retry_in_either_direction_and_preserves_later_keys():
    from bring.fork_cli import compare
    from bring.forking import run

    case = sales()
    original = run(case)
    fixed = run(correction(case, "recover"))
    for a, b, expected in ((original, fixed, "parent_only"), (fixed, original, "branch_only")):
        diff = compare(a, b)
        assert diff["changed_order"] == "team-9"
        assert diff["matches_fresh"] and not diff["same_as_parent"]
        assert [x["id"] for x in diff["alignment"]] == [op["id"] for op in original["operations"]]
        assert [x for x in diff["alignment"] if x["status"].endswith("_only")] == [
            {"id": "team-9:retry", "status": expected}]
        status = {x["id"]: x["status"] for x in diff["alignment"]}
        assert status["VIP-7:finish"] == status["team-9:lookup"] == "same"
        assert status["team-10:finish"] == "changed"
    for alternate in (
        dict(case, orders=case["orders"][:2]),
        dict(case, orders=list(reversed(case["orders"]))),
        dict(case, fault=None),
        dict(case, orders=[dict(o, policy="recover") for o in case["orders"]]),
    ):
        unrelated = run(alternate)
        with pytest.raises(ValueError):
            compare(original, unrelated)


def test_cli_malformed_input_and_incorrect_ledger_do_not_publish_a_branch(tmp_path):
    from bring.fork_cli import main

    scenario = tmp_path / "case.json"
    parent = tmp_path / "original.json"
    output = tmp_path / "branch.json"
    for raw in (b'{"orders":[],"orders":{}}', b'{"bad":NaN}', b'\xff', b'[' * 2000 + b']' * 2000):
        scenario.write_bytes(raw)
        assert main(["run", str(scenario), "-o", str(parent)]) == 2
        assert not parent.exists()
    scenario.write_bytes(canonical(sales()))
    assert main(["run", str(scenario), "-o", str(parent)]) == 0
    args = ["fork", str(parent), "--at", "team-9:checked", "--policy", "recover"]
    before = parent.read_bytes()
    assert main([*args, "-o", str(parent)]) == 2
    assert parent.read_bytes() == before
    assert main([*args, "-o", str(output)]) == 0
    assert main(["check", str(parent)]) == 1 and main(["check", str(output)]) == 0
    edited = json.loads(before)
    edited["ledger"] = edited["ledger"][:-1]
    parent.write_bytes(canonical(edited))
    refused = tmp_path / "must-not-exist.json"
    assert main([*args, "-o", str(refused)]) == 2
    assert main(["compare", str(parent), str(output), "-o", str(refused)]) == 2
    assert not refused.exists()
