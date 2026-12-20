"""Fictional records only. Never include private reviews in this directory."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "adoption.py"


def entry(i, n=2):
    row = dict(version="winnilab-pilot/1", practice=False, team=f"T-{i:04d}", consent=True,
               existing=True, attempts=[dict(minutes=5, adapter=0, production=0, help=0,
                                             result="fail" if n else "blocked")],
               ci=[dict(commit=f"{i*10+j:040x}", test="a"*64, run=str(i*10+j)) for j in range(n)])
    return dict(version="winnilab-adoption/1", worksheet=row,
                minutes=dict(failure=5 if n else None, export=9 if n else None,
                             first_ci=15*i if n else None, later_ci=200 if n==2 else None),
                status=["blocked", "pending", "returned"][n],
                reason="install" if n==0 else None, change="policy" if n==2 else None)


def run(*args, bad=False):
    result = subprocess.run([sys.executable, str(SCRIPT), *args], text=True, capture_output=True)
    assert result.returncode == (2 if bad else 0), result.stderr
    assert "T-000" not in result.stderr + result.stdout
    return result.stdout.strip()


def save(root, name, obj):
    path = root / name
    path.write_text(json.dumps(obj))
    return path


def test_two_verified_returns_and_three_attempts(tmp_path):
    entries = [entry(1), entry(2), entry(3, 0), entry(4, 0)]
    entries[3]["status"] = "abandoned"
    entries[3]["reason"] = "time"
    files = [save(tmp_path, str(i), e) for i,e in enumerate(entries)]
    signed = {e["worksheet"]["team"]: run("--fingerprint", p) for e,p in zip(entries, files)}
    args = ["--reviewed", save(tmp_path, "org", signed), *files]
    report = json.loads(run(*args))
    assert not report["adoption_target_met"] and report["awaiting_independent_review"] == 2
    second = save(tmp_path, "second", {"T-0001": signed["T-0001"]})
    args.extend(["--independent", second])
    assert not json.loads(run(*args))["adoption_target_met"]
    save(tmp_path, "second", dict(list(signed.items())[:2]))
    report = json.loads(run(*args))
    assert report["adoption_target_met"] and report["verified_repeat_teams"] == 2
    assert report["setup_started"] == 4 and report["exported_regression"] == 2
    assert report["reproduced_failure"] == report["first_ci"] == 2
    assert report["median_elapsed_minutes_to_first_ci"] == 22.5
    assert report["first_ci_minutes"] == {"0-15": 1, "16-60": 1, "over_60": 0}
    assert report["stopped_teams"] == {"abandoned": 1, "blocked": 1}
    assert [r["reason"] for r in report["fixes_by_teams_affected"]] == ["install", "time"]
    assert "a"*64 not in json.dumps(report)
    entries[0]["change"] = "application"
    save(tmp_path, "0", entries[0])
    assert not run(*args, bad=True)
    signed["T-0001"] = run("--fingerprint", files[0])
    save(tmp_path, "org", signed)
    assert not run(*args, bad=True)  # second review is stale too


def test_blank_withdrawn_and_duplicate(tmp_path):
    entries = [entry(1), entry(2), entry(3, 0), entry(4)]
    entries[2]["worksheet"]["attempts"] = []
    entries[3]["worksheet"]["consent"] = False
    files = [save(tmp_path, str(i), e) for i,e in enumerate(entries)]
    signed = {e["worksheet"]["team"]: run("--fingerprint", p) for e,p in zip(entries[:3], files)}
    args = ["--reviewed", save(tmp_path, "org", signed), "--independent",
            save(tmp_path, "second", dict(list(signed.items())[:2])), *files]
    report = json.loads(run(*args))
    assert report["eligible_teams"] == 3 and report["setup_started"] == 2
    assert not report["adoption_target_met"]
    assert not run(*args, files[0], bad=True)
    entries[1]["worksheet"]["consent"] = False
    save(tmp_path, "1", entries[1])
    assert not run(*args, bad=True)


@pytest.mark.parametrize("path,value", [
    ("worksheet.practice", True), ("worksheet.existing", False), ("minutes.failure", None),
    ("minutes.export", 16), ("minutes.first_ci", True), ("minutes.later_ci", 15),
    ("status", "pending"), ("change", "rerun"), ("reason", "private text"),
    ("raw", "private text"), ("worksheet.name", "private text"),
])
def test_invalid_entry(tmp_path, path, value):
    e = entry(1)
    parent, _, key = path.rpartition(".")
    (e[parent] if parent else e)[key] = value
    assert not run("--fingerprint", save(tmp_path, "entry", e), bad=True)
