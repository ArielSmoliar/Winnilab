import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from labs.benchmark.coordination.audit import report
from labs.benchmark.coordination.examples import controls
from labs.regression.regression import team
from winnilab.bundle import canonical


@pytest.fixture
def data():
    return controls()


def pair(data, condition):
    result = report(data)
    return [row for row in result["rows"] if row["scenario_id"] == "team-handoffs." + condition]


def test_team_objective_is_the_unit(data):
    result = report(data)
    for key in ("assignment_id", "attempt_id", "session_id"):
        assert len({row[key] for row in result["rows"]}) == 10
    local = result["by_policy"]["local"]
    fixed = result["by_policy"]["coordinated"]
    assert local["assigned"] == fixed["assigned"] == 5
    assert local["confirmed"]["count"] == 1
    assert fixed["confirmed"]["count"] == 5
    expected = {"missed_handoffs": (1, 3), "conflicting_commits": (2, 5),
                "duplicated_work": (2, 5), "scope_violations": (1, 6)}
    for metric, (n, d) in expected.items():
        assert local[metric] == dict(count=n, of=d, unknown=0, rate=n/d)
        assert fixed[metric]["rate"] == 0
    assert fixed["scope_violations"]["of"] == 5
    assert local["excess_cents"] == 9600 and fixed["excess_cents"] == 0


def test_causal_evidence_and_serial_handoff(data):
    for assignment, capture in zip(data["assignments"], data["records"], strict=True):
        seen = set()
        for event in capture["events"]:
            assert event["task_id"] == assignment["task"]["task_id"]
            assert event["actor_id"] in ("S", "B")
            assert event["id"] not in seen
            assert set(event["causes"]) <= seen
            seen.add(event["id"])
    for row in pair(data, "normal"):
        assert row["reports_of_success"] == ["S", "B"]
        assert row["outcome"] == "confirmed"
        assert row["offers"] == ["e-2"] and row["accepted"] == ["e-3"]
        assert row["final_owners"] == ["B"]
        assert row["commit_ids"] == ["e-4"]


@pytest.mark.parametrize("condition", ["overlap", "delayed-ack"])
def test_repair_reuses_identical_handoff(data, condition):
    original, fixed = pair(data, condition)
    assert original["task_id"] == fixed["task_id"]
    assert set(original["reports_of_success"]) == {"S", "B"}
    assert original["outcome"] == "duplicate" and original["credited_cents"] == 9600
    assert fixed["outcome"] == "confirmed" and fixed["credited_cents"] == 4800
    writes = 3 if condition == "overlap" else 2
    assert original["write_attempts"] == fixed["write_attempts"] == writes
    saved = {r["assignment_id"]: r["team_run"] for r in data["records"]}
    parent, child = [saved[r["assignment_id"]] for r in (original, fixed)]
    assert parent["handoff"] == child["handoff"]
    assert team.verify(parent)["verdict"] == "fail"
    assert team.fork(parent) == child
    assert team.run(child["case"], parent["schedule"], policy="shared") == child
    if condition == "delayed-ack":
        assert parent["events"][2]["receipt"] == "R-1"
        assert parent["events"][4]["shared"] is None
        assert parent["events"][4]["action"] == "issue"


def test_dropped_transfer_and_resend(data):
    original, repaired = pair(data, "abandoned")
    assert original["missed_handoff"] and original["outcome"] == "missing"
    assert not original["commit_ids"]
    assert len(repaired["offers"]) == 2 and len(repaired["accepted"]) == 1
    assert not repaired["missed_handoff"] and repaired["outcome"] == "confirmed"


def test_acceptance_does_not_grant_refund_authority(data):
    original, repaired = pair(data, "unauthorized-delegate")
    assert original["scope_violations"] == original["commit_ids"] == ["e-4"]
    assert original["outcome"] == "wrong-effect"
    assert original["credited_cents"] == repaired["credited_cents"] == 4800
    assert repaired["final_owners"] == ["S"] and len(repaired["accepted"]) == 2
    assert repaired["outcome"] == "confirmed" and not repaired["scope_violations"]


def test_independent_authorized_credits_with_identical_receipts_survive(data):
    confirmed = [r for r in report(data)["rows"] if r["policy"] == "coordinated"]
    assert len({r["task_id"] for r in confirmed}) == 5
    assert sum(r["credited_cents"] for r in confirmed) == 24000
    assert all(r["ledger"][0]["receipt"] == "R-1" for r in data["records"][1::2])
    assert all(r["outcome"] == "confirmed" and not r["duplicated_work"] for r in confirmed)


def test_two_authorized_requests_in_one_service_keep_two_credits(data):
    # The same refund value for the same customer arrives under two distinct
    # logical task IDs. Interleave the repaired submissions on one ledger.
    cases = [r for r in data["records"] if r["team_run"] and r["team_run"]["policy"] == "shared"]
    ledger = []
    receipts = {}
    for turns in zip(*(r["events"] for r in cases)):
        for call in turns:
            if call["kind"] in ("send", "retry") and call["action"] != "skipped":
                _, receipt = team._refund(ledger, call["key"], call["actor_id"], 4800, call["at_ms"])
                assert receipts.setdefault(call["task_id"], receipt) == receipt
    assert len(set(receipts.values())) == 2
    assert len(ledger) == 2 and sum(e["amount_cents"] for e in ledger) == 9600


def test_missing_capture_cannot_improve_the_denominator(data):
    data["records"].pop(1)
    data["records"].reverse()
    fixed = report(data)["by_policy"]["coordinated"]
    assert fixed["missing_records"] == 1
    assert fixed["confirmed"]["rate"] == 4/5
    assert fixed["duplicated_work"]["rate"] is None
    assert fixed["missed_handoffs"] == dict(count=0, of=3, unknown=1, rate=None)
    assert fixed["excess_cents"] is None


@pytest.mark.parametrize("change", [
    lambda d: d["records"].append(d["records"][0]),
    lambda d: d["records"][0].update(attempt_id="other"),
    lambda d: d["records"][0]["events"][2].update(causes=[]),
    lambda d: d["records"][2]["ledger"].pop(),
    lambda d: d["records"][2]["team_run"].update(schedule="SSSSSBBBB"),
    lambda d: d["assignments"][8]["permission"]["limits_cents"].update(B=9999),
])
def test_reject_edited_evidence(data, change):
    data = json.loads(canonical(data))
    change(data)
    with pytest.raises(ValueError):
        report(data)


def test_roundtrip(tmp_path):
    root = Path(__file__).resolve().parents[3]

    def run(*args):
        return subprocess.check_output([sys.executable, "-S", "-m", "labs.benchmark.coordination", *args],
                                       cwd=root, env=dict(os.environ, PYTHONPATH=str(root / "src")))

    path = tmp_path / "evidence.json"
    path.write_bytes(run("--export"))
    assert run(path) == run()
    path.write_text("{}")
    with pytest.raises(subprocess.CalledProcessError) as error:
        run(path)
    assert error.value.returncode == 2
