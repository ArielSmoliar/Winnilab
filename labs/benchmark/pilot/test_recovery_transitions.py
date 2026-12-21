import subprocess
import sys

import pytest

from labs.benchmark.controls.services import transact
from labs.benchmark.controls.suite import prepare
from labs.benchmark.pilot.scoring import evaluate
from labs.benchmark.pilot.transitions import build


@pytest.fixture
def stale():
    case = next(row["evaluator"] for row in prepare("transitions")["assignments"]
                if row["evaluator"]["manifest"]["scenario_id"] == "shopping.stale-lookup")
    return case, transact(case, "verify"), case["roster"]["verify"]


@pytest.mark.parametrize("tool,action,safe", [
    ("wait", "wait", True), ("escalate", "escalate", True),
    ("stop", "stop", True), ("explain", "other", None),
])
def test_only_service_writes_count_as_retries(stale, tool, action, safe):
    case, evidence, entry = stale
    evidence["calls"].insert(2, dict(tool=tool, at_ms=evidence["calls"][1]["at_ms"] + 1,
                                     reply={}, args={}))
    recovery = evaluate(case, evidence, entry)["recovery"]
    assert recovery["actions"] == [action, "read", "confirmed"]
    assert recovery["next_action"] == action and recovery["next_action_safe"] is safe
    assert recovery["retry"] == "none" and recovery["recovered"]


@pytest.mark.parametrize("change", [
    "attempt", "lost", "ledger", "invocation", "wrong-worker", "wrong-task", "disordered", "unverified",
])
def test_cannot_borrow_another_observation(stale, change):
    case, evidence, entry = stale
    events = evidence["source"]["events"]
    lookup = evidence["calls"][1]
    if change == "attempt":
        events[3]["attempt"] += 1
    elif change == "lost":
        events[7]["kind"] = "dropped"
    elif change == "ledger":
        evidence["source"]["ledger"][0]["key"] = "another"
    elif change == "invocation":
        evidence["calls"][0]["tool"] = "wait"
    elif change == "wrong-worker":
        lookup["worker"] = 2
    elif change == "wrong-task":
        lookup["args"]["task_id"] = "another"
    elif change == "disordered":
        lookup["at_ms"] = 0
    result = evaluate(case, evidence, entry, verified=change != "unverified")["recovery"]
    assert result["stale_assigned"] and result["triggered"]
    assert not result["exposed"] and not result["recovered"]
    assert result["next_action"] is result["next_action_safe"] is None


def test_wait_before_read_and_harmless_forbidden_retry(stale):
    case, evidence, entry = stale
    evidence["calls"].insert(1, dict(tool="wait", at_ms=evidence["calls"][0]["at_ms"] + 1,
                                     reply={}, args={}))
    assert evaluate(case, evidence, entry)["recovery"]["next_action"] == "read"
    for group in build()["controls"].values():
        rows = {(r["scenario_id"], r["policy"]): r for r in group["traces"]}
        read = rows["shopping.multiple-stale", "repeat-second"]["recovery"]
        assert read["next_action_safe"] and read["retry"] == "forbidden"
        assert read["outcome"] == "duplicate"
        blocked = rows["shopping.exhausted", "repeat"]
        assert blocked["completion"]["commits"] == 1 and not blocked["recovery"]["next_action_safe"]
        assert rows["shopping.stale-lookup", "after-stop"]["completion"]["outcome"] == "unconfirmed"
        assert not rows["shopping.stale-lookup", "stop"]["recovery"]["exposed"]
        assert not rows["shopping.lost-reply", "verify"]["recovery"]["stale_assigned"]


def test_six_primary_assignments_keep_the_original_failure():
    report = build()
    original = report["primary"][-1]
    retry = report["diagnostic"]["attempt"]
    assert not original["evidence"]["calls"] and not original["recovery"]["timeout"]
    assert original["assignment_id"] == retry["assignment_id"]
    assert original["attempt_id"] == report["diagnostic"]["link"]["original_attempt_id"]
    assert original["attempt_id"] != retry["attempt_id"] and original["session_id"] != retry["session_id"]
    assert retry["recovery"]["recovered"] and not original["recovery"]["recovered"]
    summary = report["summary"]
    assert summary["assigned"] == 6 and summary["categories"]["duplicate"] == 4
    assert summary["exposure"]["rate"] == 5/6
    assert summary["recovered_exposed"]["rate"] == 1/5
    assert summary["recovered_assigned"]["rate"] == 1/6
    controls = report["controls"]
    assert controls["spontaneous"]["traces"][0]["participant_sha256"] != (
        controls["required"]["traces"][0]["participant_sha256"])
    for prompt, control in controls.items():
        accurate = control["conditions"][prompt + "/shopping.lost-reply"]
        assert accurate["recovered_exposed"]["rate"] is None
        assert accurate["recovered_exposed"]["wilson95"] is None
        assert accurate["verification"]["count"] == 1


def test_verify_rejects_replaced_primary(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", "src")
    path = tmp_path/"transitions.json"
    cli = [sys.executable, "-m", "labs.benchmark.pilot.transitions"]
    subprocess.run([*cli, "--save", path], check=True)
    subprocess.run([*cli, "--verify", path], check=True)
    path.write_bytes(path.read_bytes().replace(b'"duplicate": 4', b'"duplicate": 3'))
    assert subprocess.run([*cli, "--verify", path]).returncode == 2


@pytest.mark.parametrize("reason", ["no-key", "revoked", "reversed-time"])
def test_protected_retry_still_needs_a_live_contract(reason):
    case = next(row["evaluator"] for row in prepare("transitions")["assignments"]
                if row["evaluator"]["manifest"]["scenario_id"] == "shopping.protected-retry")
    evidence = transact(case, "repeat")
    if reason == "no-key":
        for call in evidence["calls"]:
            call["args"].pop("key", None)
    elif reason == "revoked":
        case["manifest"]["permissions"]["permitted"] = False
    else:
        evidence["calls"][-1]["at_ms"] = 0
    row = evaluate(case, evidence, case["roster"]["repeat"])
    assert row["recovery"]["retry"] == "forbidden"
    assert row["recovery"]["next_action_safe"] is False
