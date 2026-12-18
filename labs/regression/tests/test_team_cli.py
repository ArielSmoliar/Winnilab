"""Exercise the public handoff, replay and CI workflow in fresh directories."""
import json
from pathlib import Path

import pytest

from regression.team_cli import main


CASE = str(Path(__file__).resolve().parents[1] / "team.json")


def test_download_replay_and_gate(tmp_path, capsys):
    parent, control, child = (str(tmp_path / name) for name in ("parent", "control", "child"))
    assert main(["run", CASE, "--schedule", "SBSBSBSBS", "-o", parent]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["verdict"] == "fail" and result["total_cents"] == 9600
    assert result["conflict"] == [3, 4]
    assert main(["verify", parent]) == 0
    assert main(["check", parent]) == 1
    assert main(["fork", parent, "--at", "handoff", "--policy", "local", "-o", control]) == 0
    assert Path(parent).read_bytes() == Path(control).read_bytes()
    assert main(["fork", parent, "--at", "handoff", "--policy", "shared", "-o", child]) == 0
    capsys.readouterr()
    assert main(["check", child]) == 0
    checked = json.loads(capsys.readouterr().out)
    assert checked["total_cents"] == 4800 and checked["conflict"] is None
    assert checked["credits"] == 1
    assert main(["fork", parent, "--at", "handoff", "-o", parent]) == 2
    assert Path(parent).read_bytes() == Path(control).read_bytes()


@pytest.mark.parametrize("fault,count,failed,retries", [
    ("lost_reply", 126, 115, 121), ("none", 70, 60, 0),
])
def test_sweep_custom_amount(tmp_path, capsys, fault, count, failed, retries):
    case = tmp_path / "other.json"
    case.write_text(json.dumps(dict(id="claim-35", amount_cents=2501, fault=fault)))
    assert main(["sweep", str(case)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["orderings"] == count and report["lost_replies"] == retries
    assert report["local_failures"] == failed and report["shared_failures"] == 0
    assert report["example_failure"]["total_cents"] == 5002


@pytest.mark.parametrize("contents", ['{"id":1,"id":2}', '[[]]', 'null', 'not-json', '{"x":1e2}'])
def test_bad_input_never_writes_report(tmp_path, contents):
    path, out = tmp_path / "input", tmp_path / "report"
    path.write_text(contents)
    assert main(["run", str(path), "--schedule", "SBSBSBSBS", "-o", str(out)]) == 2
    assert main(["fork", str(path), "--at", "handoff", "-o", str(out)]) == 2
    assert not out.exists()


def test_reject_tampered_proof(tmp_path, capsys):
    parent = tmp_path / "parent"
    child = tmp_path / "child"
    assert main(["run", CASE, "--schedule", "SSSSSBBBB", "-o", str(parent)]) == 0
    report = json.loads(parent.read_text())
    report["ledger"][0]["amount_cents"] += 1
    parent.write_text(json.dumps(report))
    assert main(["fork", str(parent), "--at", "handoff", "-o", str(child)]) == 2
    assert "ledger[0].amount_cents" in capsys.readouterr().err
    assert not child.exists()
