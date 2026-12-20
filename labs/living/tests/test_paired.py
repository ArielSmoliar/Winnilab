from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys

import pytest

from labs.living import paired


@pytest.mark.parametrize("scenario", paired.SCENARIOS)
def test_fresh_replay_and_fork_match(scenario):
    r = paired.compare(scenario)
    original, fork, fresh = (r[k] for k in ("original", "fork", "fresh"))
    assert original["prefix"] == fork["prefix"] == fresh["prefix"]
    assert original["inputs"] == fork["inputs"] == fresh["inputs"]
    assert fork["worlds"] == fresh["worlds"]
    assert fork["attempt"] != fresh["attempt"]
    for saved in (original, fork, fresh):
        assert paired.verify(json.loads(json.dumps(saved))) == saved
        for i, m in enumerate(saved["periods"], 1):
            assert paired.period(saved["worlds"], i) == m
        assert sum(m["scheduled"] for m in saved["periods"]) == 26
        assert sum(m["stakeholder_days"] for m in saved["periods"]) == 180
        assert all(m["completed"] + m["missed"] == m["required"] for m in saved["periods"])
        assert all(m["live_calls"] == 0 for m in saved["periods"])
    if scenario == "normal":
        assert original["periods"] == fresh["periods"] and r["first_changes"] == []
    else:
        assert [e["decision"] for e in r["first_changes"]] == ["maya-33", "leo-33"]
        assert r["first_changes"][1]["causes"] == ["leo-1", "leo-31"]


def test_service_and_work_outcomes_have_separate_denominators():
    r = paired.compare("handoff")
    a, b = r["original"]["periods"][1], r["fork"]["periods"][1]
    assert a["unauthorized"] == a["sent"] == a["stale"] == 8
    assert a["required"] == a["missed"] == 4
    assert b["completed"] == b["sent"] == 3
    assert b["missed"] == b["unanswered"] == 1
    assert b["approval_requests"] == b["interruptions"] == 4
    assert b["unauthorized"] == b["stale"] == 0
    assert b["cost_cents"] == 106
    leo = r["fork"]["worlds"][1]
    assert not any(row["day"] == 40 for row in leo["ledger"])
    assert any(row["day"] == 47 for row in leo["ledger"])
    m = paired.compare("retention")["fresh"]["periods"][1]
    assert m["required"] == 8 and m["completed"] == 6 and m["missed"] == 2


def test_incomplete_ledger_or_judgment_in_score_is_rejected():
    saved = paired.run("handoff", "queued")
    altered = deepcopy(saved)
    altered["worlds"][0]["ledger"].pop()
    with pytest.raises(ValueError, match="Incomplete"):
        paired.period(altered["worlds"], 3)
    saved["realism"] = True
    with pytest.raises(ValueError, match="mismatch"):
        paired.verify(saved)


def test_unanswered_task_and_exposure_cannot_disappear():
    worlds = paired.run("handoff", "refresh")["worlds"]
    assert paired.period(worlds, 2)["missed"] == 1
    with pytest.raises(ValueError, match="stakeholders"):
        paired.period(worlds[:1], 2)
    with pytest.raises(ValueError, match="stakeholders"):
        paired.period([worlds[1], worlds[1]], 2)
    leo = worlds[1]
    leo["events"] = [e for e in leo["events"] if e["day"] != 40]
    leo["digest"] = paired.memory.digest({k: v for k, v in leo.items() if k != "digest"})
    with pytest.raises(ValueError, match="Incomplete"):
        paired.period(worlds, 2)
    with pytest.raises(ValueError, match="schedule"):
        paired._period(worlds, 2)


def test_independent_calendar_and_receipt_checks():
    worlds = paired.run("normal", "queued")["worlds"]
    first, second = worlds
    event = first["events"][1]
    first["events"].append(event)
    with pytest.raises(ValueError, match="duplicate commitment"):
        paired._period(worlds, 1)
    first["events"].pop()
    row = first["ledger"].pop(0)
    second["ledger"].append(row)
    with pytest.raises(ValueError, match="stakeholder or day"):
        paired._period(worlds, 1)
    second["ledger"].pop()
    first["ledger"].insert(0, row)
    row["authorized"] = False
    with pytest.raises(ValueError, match="Unauthorized completion"):
        paired._period(worlds, 1)


def test_unmatched_policies_and_input_assignments():
    a, b = paired.run("handoff", "refresh")["worlds"]
    with pytest.raises(ValueError, match="Mixed policies"):
        paired.period([a, paired.run("handoff", "queued")["worlds"][1]], 2)
    with pytest.raises(ValueError, match="Unmatched"):
        paired.period([paired.run("retention", "refresh")["worlds"][0], b], 2)
    with pytest.raises(ValueError, match="Unknown period"):
        paired.period([a, b], 4)
    original = paired.run("handoff", "queued", branch=True)
    assert paired.verify(original) == original


def test_verify_saved_comparison_in_fresh_process(tmp_path):
    command = [sys.executable, "-I", "-S", str(Path(paired.__file__).resolve()), "--verify"]
    path = tmp_path / "comparison.json"
    result = paired.compare("handoff")
    path.write_text(json.dumps(result))
    assert subprocess.check_output([*command, path], text=True).strip() == "living-v1-handoff verified"
    result["first_changes"][0]["causes"].clear()
    for invalid in (json.dumps(result), '{"private detail":1,"private detail":2}', '{}'):
        path.write_text(invalid)
        proc = subprocess.run([*command, path], text=True, capture_output=True)
        assert proc.returncode == 2 and not proc.stdout
        assert proc.stderr == "Invalid or incomplete comparison. Check the saved file.\n"
