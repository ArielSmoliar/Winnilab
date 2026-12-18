"""Test incident → verified evidence → regression without trusting shareable reports."""
import json
from pathlib import Path

import pytest
from evidence_lab import extract, verify
from evidence_lab.incident import read
from evidence_lab.incident_cli import main
from evidence_lab.cli import main as evaluate
from regression import replay

HERE = Path(__file__).resolve().parents[1]
PAIR = [str(HERE / f"examples/incident/{name}.json") for name in ("trace", "ledger")]


def test_end_to_end(tmp_path, capsys):
    report, handoff = (str(tmp_path / f"{key}.json") for key in ("incident", "handoff"))
    assert main(["analyze", *PAIR]) == 0
    assert json.loads(capsys.readouterr().out) == read(HERE.parents[1] / "docs/demos/m13-incident.json")
    assert main(["analyze", *PAIR, "-o", report]) == 0
    assert main(["verify", report, *PAIR]) == 0
    assert main(["verify", report, PAIR[0]]) == 2
    assert main(["handoff", *PAIR, "-o", handoff]) == 0
    original = verify(read(handoff))
    assert original["report"]["matched"] == 1
    assert replay(extract(original, "original"))["status"] == "fail"
    assert evaluate(["check", handoff, "--deadline-ms", "400"]) == 1
    assert evaluate(["check", handoff, "--deadline-ms", "401"]) == 0
    # Never overwrite an existing case, even if the new operation would succeed.
    assert main(["analyze", PAIR[0], "-o", report]) == 2
    assert main(["verify", report, *PAIR]) == 0
    assert main(["handoff", *PAIR, "-o", handoff]) == 2
    assert read(handoff) == original


@pytest.mark.parametrize("edit", ["amount", "key", "type", "additional"])
def test_verify_is_exact_and_never_echoes_untrusted_edits(tmp_path, capsys, edit):
    report = tmp_path / "private-mark.json"
    assert main(["analyze", *PAIR, "-o", str(report)]) == 0
    data = read(report)
    if edit == "type":
        data["attempts"][0]["attempt"] = True
    elif edit == "amount":
        data["amount_cents"] = 1
    elif edit == "key":
        data["private-mark"] = "private-mark"
    else:
        data["commits"].append({"new": "private-mark"})
    report.write_text(json.dumps(data))
    assert main(["verify", str(report), *PAIR]) == 2
    logs = capsys.readouterr()
    assert "private-mark" not in logs.out + logs.err


def test_no_handoff_for_unproven_or_incompatible_duplicate(tmp_path):
    destination = tmp_path / "output.json"
    ledger = read(PAIR[1])
    trial = tmp_path / "ledger.json"
    for change in (None, dict(complete=False), dict(commits=ledger["commits"][1:]),
                   dict(commits=[ledger["commits"][0], dict(ledger["commits"][1], at_ms=109)])):
        args = [PAIR[0]]
        if change:
            trial.write_text(json.dumps(ledger | change))
            args.append(str(trial))
        assert main(["handoff", *args, "-o", str(destination)]) == 2
        assert not destination.exists()
