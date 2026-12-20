from copy import deepcopy
import json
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
