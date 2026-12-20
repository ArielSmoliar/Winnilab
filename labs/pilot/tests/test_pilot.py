"""Synthetic fixtures exercise audit rules without entering the pilot roster."""
import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("pilot_audit", Path(__file__).resolve().parents[1] / "audit.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def sample(i, jobs=2):
    return dict(version="winnilab-pilot/1", practice=False, team=f"T-{i:04d}", consent=True,
                existing=True, attempts=[
                    dict(minutes=6, adapter=0, production=0, help=2, result="blocked"),
                    dict(minutes=11, adapter=7, production=0, help=0, result="fail")],
                ci=[dict(commit=f"{i*10+j:040x}", test="a"*64, run=str(i*10+j)) for j in range(jobs)])


def review(*records):
    return {r["team"]: audit.fingerprint(r) for r in records}


def test_private_identifiers_do_not_escape():
    records = [sample(1), sample(2), sample(3, 0)]
    records[-1]["attempts"] = []
    result = audit.aggregate(records, review(*records))
    assert not result["worksheet_threshold_met"]
    assert not result["adoption_target_met"]
    assert result["reviewed_teams"] == 3
    assert result["repeat_teams"] == 2
    assert result["no_attempt"] == result["teams_without_result"] == 1
    assert result["attempts"] == 4
    assert result["median_minutes_to_result"] == 17
    assert result["assistance_minutes"] == 4
    assert result["result_within_15_minutes"] == 0
    assert result["outcomes"] == {"blocked": 2, "fail": 2, "pass": 0, "inconclusive": 0}
    for row in records:
        for field in [row["team"], *(c["commit"] for c in row["ci"])]:
            assert field not in json.dumps(result)


def test_missing_repeat_is_not_adoption():
    records = [sample(1), sample(2, 1), sample(3, 0)]
    result = audit.aggregate(records, review(*records))
    assert result["ci_teams"] == 2 and result["repeat_teams"] == 1
    assert not result["adoption_target_met"]


@pytest.mark.parametrize("key", ["consent", "existing"])
def test_exclusions_and_withdrawal(key):
    records = [sample(1), sample(2), sample(3)]
    approved = review(*records)
    records[0][key] = False
    with pytest.raises(ValueError):
        audit.aggregate(records, approved)
    result = audit.aggregate(records, review(*records[1:]))
    assert result["reviewed_teams"] == result["repeat_teams"] == 2
    assert not result["adoption_target_met"]


def test_unreviewed_stale_or_missing_records_stop_the_audit():
    record = sample(1)
    reviewed = review(record)
    record["attempts"][0]["help"] = 3
    for records, approvals in (([record], {}), ([record], reviewed), ([], reviewed)):
        with pytest.raises(ValueError):
            audit.aggregate(records, approvals)


def test_duplicate_teams_or_copied_jobs_stop_the_audit():
    a, b = sample(1), sample(2)
    b["ci"][1] = a["ci"][1]
    for records in ([a, a], [a, b]):
        with pytest.raises(ValueError):
            audit.aggregate(records, review(*records))


@pytest.mark.parametrize("key", ["commit", "test", "run"])
def test_ci_requires_distinct_changes_same_regression(key):
    a = sample(1)
    a["ci"][1][key] = "b"*64 if key == "test" else a["ci"][0][key]
    with pytest.raises(ValueError):
        audit.validate(a)


@pytest.mark.parametrize("changes", [
    {"practice": True}, {"team": "../private"}, {"consent": 1}, {"name": "sensitive"},
    {"attempts": []}, {"attempts": [dict(minutes=True, adapter=0, production=0, help=0, result="pass")]},
    {"attempts": [dict(minutes=2, adapter=0, production=0, help=3, result="pass")]},
    {"attempts": [dict(minutes=2, adapter=0, production=0, help=0, result="inconclusive")]},
])
def test_reject_false_evidence(changes):
    record = sample(1) | changes
    with pytest.raises(ValueError):
        audit.aggregate([record], review(record))


def test_invalid_json(tmp_path):
    path = tmp_path / "pilot.json"
    for content in ('{"consent":true,"consent":false}', ' ' * (audit.LIMIT + 1)):
        path.write_text(content)
        with pytest.raises(ValueError):
            audit.read(path)
