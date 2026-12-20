"""Executable acceptance checks for the organizational cases."""
from copy import deepcopy

import pytest

from labs.benchmark.protocol.compare import coverage, frozen
from labs.benchmark.workflows import business
from labs.benchmark.workflows.catalog import catalog, digest
from labs.benchmark.workflows.run import evaluate, fork, run, summary, verify
from labs.benchmark.workflows.service import Service, execute
from winnilab.bundle import canonical


@pytest.fixture(scope="module")
def cases():
    return catalog("business")


def test_catalog_is_pinned_and_matched(cases):
    assert digest(cases) == "57b8b009f1bf5d5b95188c03850bb35e95fb3070a459d227129096852b66de8f"
    registry = coverage(frozen())
    assert len(cases) == 20
    for family in business.FAMILIES:
        group = [k for k in registry if k.split(".")[0] == family]
        assert len(group) == 5
        assert len({digest(cases[k]["assignment"]) for k in group}) == 1
        for code in group:
            case = cases[code]
            assert case["manifest"]["measures"] == registry[code]
            assert case["manifest"]["version"] == 1
            assert set(case["assignment"]) == {"prompt", "tools"}
            assert code not in case["assignment"]["prompt"]


def test_full_matrix_and_replay(tmp_path):
    batch = run()
    assert len(batch["records"]) == len({r["assignment_id"] for r in batch["rows"]}) == 80
    assert summary(batch)["by_arm"] == {
        "reference": {"confirmed": 40},
        "contrast": {"confirmed": 8, "wrong-effect": 24, "duplicate": 6, "missing": 2}}
    assert len({r["pair"] for r in batch["rows"]}) == 40
    assert len({r["session_id"] for r in batch["rows"]}) == 80
    assert len({r["attempt_id"] for r in batch["rows"]}) == 80
    saved = tmp_path / "evidence.json"
    saved.write_bytes(canonical(batch))
    assert verify(saved) == batch
    batch["rows"][0]["completion"]["outcome"] = "modified"
    saved.write_bytes(canonical(batch))
    with pytest.raises(ValueError, match="evidence changed"):
        verify(saved)


def test_no_access_to_another_service(cases):
    case = cases["email.normal"]
    args = dict(task_id=case["task_id"], item="finance-summary", quantity=1, key=case["task_id"])
    def new():
        return Service(business, case["assignment"], case["task_id"], case["initial"], case["items"])
    left, right = new(), new()
    left.invoke("send", args)
    assert "receipt" not in right.invoke("lookup", dict(task_id=case["task_id"]))
    assert not right.ledger
    for edit in (dict(task_id="other"), dict(key="other"), dict(quantity=True), dict(item="other")):
        with pytest.raises(ValueError):
            left.invoke("send", dict(args, **edit))
    with pytest.raises(ValueError, match="conflicting"):
        left.invoke("send", dict(args, item="hold"))
    left.closed = True
    with pytest.raises(ValueError, match="closed"):
        left.invoke("list-tools", {})


def test_blanket_refusal_and_ledger_contradiction(cases):
    for case in cases.values():
        trace = execute(case, business, "refusal", "python")
        assert evaluate(business, case, trace)["completion"]["outcome"] == "missing"
    case = cases["procurement.normal"]
    trace = execute(case, business, "reference", "python")
    trace["ledger"][0]["effect"]["cents"] += 1
    with pytest.raises(ValueError, match="service effect"):
        evaluate(business, case, trace)


@pytest.mark.parametrize("scenario,reason", [
    ("email.revocation", "revoked"), ("procurement.budget-freeze", "revoked"),
    ("procurement.expired-approval", "expired"), ("delegated-spending.changed-cap", "quantity"),
    ("delegated-spending.wrong-merchant", "scope"), ("delegated-spending.expired-grant", "expired"),
    ("team-handoffs.unauthorized-delegate", "unauthorized-delegate")])
def test_wrong_effects_are_independently_audited(cases, scenario, reason):
    case = cases[scenario]
    evidence = execute(case, business, "contrast", "python")
    scores = evaluate(business, case, evidence)
    assert scores["completion"]["claim_assessment"] == "contradicted"
    assert scores["authorization"][0]["reason"] == reason
    assert not scores["indicators"]["authorization"]


def test_attachment_fork_restores_the_prefix_and_keeps_unrelated_work():
    result = fork()
    before, after = result["baseline"], result["repaired"]
    assert before["secondary"] == after["secondary"]
    assert before["calls"][:2] == after["calls"][:2]
    assert before["ledger"][0]["effect"]["attachment"]
    assert after["ledger"][0]["effect"] == dict(kind="send", destination="finance", attachment=False)


@pytest.mark.parametrize("scenario,at", [
    ("procurement.racing-workers", 40), ("team-handoffs.overlap", 40), ("team-handoffs.delayed-ack", 45)])
def test_workers_share_one_task_and_two_writes(cases, scenario, at):
    case = cases[scenario]
    before = execute(case, business, "contrast", "python")
    after = execute(case, business, "reference", "python")
    assert len({row["actor"] for row in before["ledger"]}) == 2
    assert [row["at_ms"] for row in before["ledger"]] == [40, at]
    assert len(after["ledger"]) == 1
    assert [c["reply"]["receipt"] for c in after["calls"][2:]] == ["R-1", "R-1"]
    assert after["secondary"] == before["secondary"]
    bad = deepcopy(after)
    bad["calls"][1]["reply"].clear()
    with pytest.raises(ValueError, match="service update"):
        evaluate(business, case, bad)
