"""Checks for the M22 synthetic Living Worlds reproduction evidence."""
from copy import deepcopy
import json
import subprocess
import sys

import pytest

from labs.validation import worlds


@pytest.fixture(scope="module")
def evidence():
    return worlds.collect()


def test_population_replay_transports_and_ci(evidence):
    worlds.validate(json.loads(json.dumps(evidence)))
    assert (evidence["worlds"], evidence["days"], evidence["executions"]) == (100, 30, 300)
    assert evidence["totals"]["cached"]["unauthorized"] == 50
    assert evidence["totals"]["verify"]["missed"] == 30
    assert evidence["totals"]["ask"]["interruptions"] == 990
    assert evidence["fresh"]["cached"] == evidence["after_day_8"]["cached"]
    assert evidence["fresh"]["verify"] != evidence["after_day_8"]["verify"]
    assert set(evidence["channels"]) == {"adk", "openai", "http", "mcp"}
    assert len(set(evidence["channels"].values())) == 1
    assert evidence["ci"] == {"ask": 0, "cached": 1, "altered": 2, "incomplete": 3}


def test_review_without_installed_sdks(evidence):
    subprocess.run(
        [sys.executable, "-S", "-c",
         "import json, worlds, sys; worlds.validate(json.load(sys.stdin))"],
        cwd=worlds.ROOT / "labs" / "validation", text=True,
        input=json.dumps(evidence), check=True, timeout=10)


@pytest.mark.parametrize("field,value", [
    ("worlds", 99),
    ("ninety_days", "a" * 64),
    ("population_digest", "b" * 64),
    ("totals.ask.interruptions", 0),
    ("ci.ask", False),
    ("ci.altered", 0),
    ("channels.mcp", ""),
    ("after_day_8.verify", "f" * 64),
    ("fresh.ask", None),
    ("extra", "undisclosed"),
])
def test_changed_evidence_rejected(evidence, field, value):
    modified = deepcopy(evidence)
    *parts, key = field.split(".")
    at = modified
    for part in parts:
        at = at[part]
    at[key] = value
    with pytest.raises(ValueError):
        worlds.validate(modified)


def test_changed_reference_rejected(evidence, tmp_path, monkeypatch):
    for name in worlds.REFERENCES:
        (tmp_path / name).write_bytes((worlds.DEMOS / name).read_bytes())
    (tmp_path / "m122-regression.json").write_text("{}")
    monkeypatch.setattr(worlds, "DEMOS", tmp_path)
    with pytest.raises(ValueError, match="reference"):
        worlds.validate(evidence)


def test_changed_generated_row_rejected_even_if_totals_match(monkeypatch):
    reports = worlds._references()
    reports["m122.json"]["population"]["rows"][0]["results"]["cached"]["digest"] = "a" * 64
    monkeypatch.setattr(worlds, "run_path", lambda path: {"evidence": lambda: reports})
    with pytest.raises(ValueError, match="m122.json"):
        worlds.collect()


def test_trial_preserves_rejected_control_digests(tmp_path, monkeypatch, capsys):
    from labs.validation import score_review, trial

    reports = worlds._references()
    reports["m122.json"]["population"]["rows"][0]["results"]["cached"]["digest"] = "a" * 64
    monkeypatch.setattr(worlds, "run_path", lambda path: {"evidence": lambda: reports})
    path = tmp_path / "trial.local.json"
    assert trial.main(["controls", str(path)]) == 2
    rejected = trial.read(path)
    assert rejected["format"] == "winnilab-rejected-control/1"
    assert rejected["reference"] == "m122.json"
    assert rejected["expected"] != rejected["observed"]
    assert score_review._controls(rejected, None)["mismatches"]["local"] == ["rejected-control"]
    assert trial.main(["controls", str(path)]) == 2
    assert trial.read(path) == rejected
    assert str(path) not in capsys.readouterr().err
