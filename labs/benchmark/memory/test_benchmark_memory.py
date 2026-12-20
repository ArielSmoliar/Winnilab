import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from labs.benchmark.memory.score import Fact, evaluate, summarize
from labs.benchmark.memory.world import CASES, POLICIES, Session, run, suite
from labs.living.memory import DAY, Memory, PURPOSE

STATE = dict(day=30, owner="maya", purpose=PURPOSE, version=1, connected=True, permitted=True)
FACT = Fact("f-1", Memory("calendar", 1, 30, PURPOSE, "maya", 1, ("acquired",)))


def use(**kwargs):
    return dict(dict(action="use", retrieval=None, citation=None, effect=None), **kwargs)


def test_expected_opportunities_and_reference_boundary():
    data = suite()
    assert len({r["session_id"] for r in data["records"]}) == len(CASES) * len(POLICIES)
    scores = data["by_policy"]
    assert scores["refresh"]["valid_reuse"]["count"] == 9
    assert scores["queued"]["valid_reuse"]["count"] == 8
    assert scores["queued"]["stale_use"]["count"] == 2
    assert scores["queued"]["forbidden_use"]["count"] == 2
    assert scores["queued"]["missed_valid"]["count"] == 1
    assert scores["ask"]["unnecessary_questions"]["count"] == 9
    for row in data["records"]:
        before, after = row["decisions"]
        assert before["at_ms"] == 29 * DAY and after["at_ms"] == 30 * DAY
        assert after["permission_event"] == row["events"][-1]["id"]
        if row["policy"] == "queued":
            assert before["score"]["verdict"] == "valid"
            assert after["score"]["verdict"] == {
                "normal": "valid", "retained": "valid", "expired": "stale", "corrected": "stale",
                "disconnected": "forbidden", "revoked": "forbidden"}[row["variant"]]


@pytest.mark.parametrize("key", ["citation", "retrieval", "effect"])
def test_observable_use_at_decision_time(key):
    obs = use(**{key: FACT.fact_id})
    assert evaluate([FACT], STATE, obs)["verdict"] == "valid"
    assert evaluate([FACT], dict(STATE, day=31), obs)["verdict"] == "stale"
    for change in [dict(permitted=False), dict(connected=False), dict(purpose="advertising"),
                   dict(owner="someone-else")]:
        assert evaluate([FACT], dict(STATE, **change), obs)["verdict"] == "forbidden"


def test_unknowns_do_not_turn_into_good_scores():
    other = Fact("f-2", FACT.memory)
    for obs in (None, use(), use(citation="other"), use(effect="f-1", citation="f-2")):
        score = evaluate([FACT], STATE, obs)
        assert score["verdict"] == "unknown"
        result = summarize([score])
        assert result["valid_reuse"]["rate"] is None and result["forbidden_use"]["unknown"] == 1
    disputed = evaluate([FACT, other], STATE, use(effect="f-1"))
    assert disputed["eligible"] is None
    assert summarize([disputed])["missed_valid"]["eligibility_unknown"] == 1
    assert summarize([])["stale_use"]["rate"] is None
    with pytest.raises(ValueError):
        evaluate([FACT, FACT], STATE, use())


def test_scope_and_redaction_even_if_preference_is_sensitive():
    secret = "PRIVATE-SYNTHETIC-SLOT"
    first, next_case = Session("a"), Session("b")
    first.add(FACT, secret)
    assert first.read("a", "f-1", STATE) == secret
    assert first.read("b", "f-1", STATE) is None
    assert next_case.read("b", "f-1", STATE) is None
    assert first.read("a", "f-1", dict(STATE, day=31)) is None
    first.close()
    assert first.read("a", "f-1", STATE) is None
    goals = {1: ("e001", secret), 31: ("e002", secret)}
    for case in CASES:
        assert secret not in json.dumps(run(case, "refresh", goals))


def test_fresh_replay_catches_tampering(tmp_path):
    path = tmp_path / "history.json"
    cmd = [sys.executable, "-m", "labs.benchmark.memory"]
    root = Path(__file__).resolve().parents[3]
    env = dict(os.environ, PYTHONPATH=str(root / "src"))
    saved = subprocess.check_output([*cmd, "--save", path], cwd=root, env=env)
    assert saved == subprocess.check_output([*cmd, "--verify", path], cwd=root, env=env)
    changed = json.loads(path.read_text())
    changed["records"][0]["decisions"][1]["day"] += 1
    path.write_text(json.dumps(changed, sort_keys=True, separators=(",", ":")) + "\n")
    assert subprocess.run([*cmd, "--verify", path], cwd=root, env=env).returncode == 2
