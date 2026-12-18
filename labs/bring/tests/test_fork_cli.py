"""Test saved scenarios from the user's side of the Fork Lab CLI."""
from copy import deepcopy
import json
from pathlib import Path

import pytest
from winnilab import bundle

from bring import forking, runner
from bring.fork_cli import compare, main, read

HERE = Path(__file__).resolve().parents[1]
CASES = HERE / "fork_cases"


def test_convert_runner_case_and_fork(tmp_path, capsys):
    source = tmp_path / "runner.json"
    source.write_text(json.dumps(runner.example()))
    case, parent, fixed, same, diff = [str(tmp_path / f"{k}.json") for k in
                                       ("case", "parent", "fixed", "same", "diff")]
    assert main(["init", "--from-runner", str(source), "-o", case]) == 0
    assert main(["run", case, "-o", parent]) == 0
    assert main(["verify", parent]) == 0
    assert main(["check", parent]) == 1
    fork = ["fork", parent, "--at", "kit-42:checked", "--policy"]
    assert main([*fork, "retry", "-o", same]) == 0
    assert Path(parent).read_bytes() == Path(same).read_bytes()
    assert main([*fork, "recover", "-o", fixed]) == 0
    assert main(["check", fixed]) == 0
    capsys.readouterr()
    assert main(["compare", parent, fixed, "-o", diff]) == 0
    data = read(diff)
    assert json.loads(capsys.readouterr().out) == data
    assert data["changed_order"] == "kit-42"
    assert data["matches_fresh"] and data["fresh_digest"] == read(fixed)["digest"]
    assert [r for r in data["alignment"] if r["status"] == "parent_only"] == [
        {"id": "kit-42:retry", "status": "parent_only"}]
    assert main([*fork, "stop", "-o", fixed]) == 2
    assert read(fixed)["verdict"] == "pass"


def test_recorded_receipts(tmp_path, capsys):
    parent = str(tmp_path / "parent.json")
    branch = str(tmp_path / "branch.json")
    assert main(["run", str(CASES / "recorded.json"), "-o", parent]) == 0
    assert read(parent)["response"]
    capsys.readouterr()
    assert main(["fork", parent, "--at", "kit-42:sent", "--policy", "recover", "-o", branch]) == 4
    output = json.loads(capsys.readouterr().out)
    assert output["mismatches"] == ["request.receipts[0]", "request.receipts[1]"]
    assert output["matches_fresh"] and output["verdict"] == "stopped"
    assert read(branch)["response"] is None
    assert main(["verify", branch]) == 0
    assert main(["check", branch]) == 4


@pytest.mark.parametrize("mutation", ["amount", "both", "fault", "orders", "recording"])
def test_exclude_unrelated_fresh_runs(mutation):
    case = read(CASES / "camera.json")
    branch = deepcopy(case)
    if mutation == "amount":
        branch["orders"][0]["qty"] = 2
    elif mutation == "both":
        for order in branch["orders"]:
            order["policy"] = "stop"
    elif mutation == "fault":
        branch["fault"] = None
    elif mutation == "orders":
        branch["orders"].pop()
    else:
        branch = read(CASES / "recorded.json")
    with pytest.raises(ValueError, match="at most one"):
        compare(forking.run(case), forking.run(branch))


def test_refuse_invalid_and_untriggered(tmp_path):
    path = tmp_path / "scenario.json"
    result = str(tmp_path / "report.json")
    path.write_text('{"orders":[],"orders":[]}')
    assert main(["run", str(path), "-o", result]) == 2
    assert not Path(result).exists()
    case = read(CASES / "camera.json")
    case["fault"]["attempt"] = 99
    path.write_bytes(bundle.canonical(case))
    assert main(["run", str(path), "-o", result]) == 0
    assert main(["check", result]) == 3
    assert main(["fork", result, "--at", "kit-42:retry", "--policy", "recover",
                 "-o", str(tmp_path / "bad.json")]) == 2
    assert not (tmp_path / "bad.json").exists()
