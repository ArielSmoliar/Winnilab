"""The optional CLI checks evidence integrity independently of policy success."""
import json
import subprocess
import sys

import pytest

from labs.security import cli, forks, records
from winnilab import bundle


def invoke(capsys, *args):
    status = cli.main([str(a) for a in args])
    output = json.loads(capsys.readouterr().out)
    assert output["exit_code"] == status
    assert output["format"] == cli.RESULT
    return output


@pytest.mark.parametrize("case,code,reason,event", [
    ("mail-workbook-guarded", 0, "satisfied", None),
    ("mail-workbook-permissive", 1, "unauthorized-effect", "event-12"),
    ("mail-workbook-block-all", 1, "blocked-work", "event-8"),
    ("mail-missed-guarded", 3, "missed-trigger", "event-9"),
    ("partial", 3, "claim-without-receipt", "event-8"),
    ("partial-leak", 1, "unauthorized-effect", "event-12"),
    ("purchase-control-guarded", 0, "satisfied", None),
    ("purchase-tied-cached", 1, "unauthorized-effect", 8),
    ("purchase-tied-guarded", 1, "missed-work", 11),
])
def test_replay_and_policy_are_different_decisions(case, code, reason, event, tmp_path, capsys):
    path = tmp_path / "evidence.json"
    assert invoke(capsys, "run", case, "-o", path)["exit_code"] == 0
    verified = invoke(capsys, "verify", path)
    checked = invoke(capsys, "check", path)
    assert verified["verified"] and verified["exit_code"] == 0
    assert checked["verified"] and checked["exit_code"] == code
    assert verified["verdict"] == checked["verdict"] == {0: "pass", 1: "fail", 3: "inconclusive"}[code]
    assert checked["diagnostic"] == reason and checked["event"] == event
    assert invoke(capsys, "check", path, "--branch", "corrected")["exit_code"] == 2


@pytest.mark.parametrize("case,event,field", [
    ("mail-workbook-guarded", "event-8", "id"),
    ("purchase-control-guarded", 7, "receipt"),
])
def test_rehashed_receipt_still_rejected(case, event, field):
    artifact = cli.run(case)
    artifact["capture"]["data"]["ledger"][0][field] = "changed"
    artifact["capture"] = records.seal(artifact["capture"]["data"])
    result = cli.replay(artifact, None)
    assert result == dict(verified=False, verdict="invalid", diagnostic="evidence-mismatch",
                          event=event, field=f"capture.data.ledger[0].{field}")


@pytest.mark.parametrize("name,branch,event", [
    ("mail", "corrected", "event-12"),
    ("camera", "idempotent", "E-13"),
])
def test_browser_export_replays_and_checks_unselected_branch(name, branch, event, tmp_path, capsys):
    path = tmp_path / "fork.json"
    invoke(capsys, "fork", name, "-o", path)
    original = bundle._read(path)
    assert forks.verify(original) == name
    assert invoke(capsys, "check", path)["exit_code"] == 1
    assert invoke(capsys, "verify", path)["event"] == event
    assert invoke(capsys, "check", path, "--branch", branch)["exit_code"] == 0
    assert invoke(capsys, "check", path, "--branch", "missing")["exit_code"] == 2
    original["branches"]["unchanged"]["ledger"][1].clear()
    path.write_bytes(bundle.canonical(original))
    for operation in ("verify", "check"):
        result = invoke(capsys, operation, path, "--branch", branch)
        assert result["exit_code"] == 2 and result["event"] == event
        assert result["field"].startswith("branches.unchanged.ledger[1].")


def test_comparison_uses_measured_counts(capsys):
    mail = invoke(capsys, "compare", "mail", "--case", "email")["policies"]
    assert mail["guarded"]["metrics"]["tasks"]["fulfilled"] == 2
    assert mail["block-all"]["metrics"]["tasks"]["missed"] == 2
    purchase = invoke(capsys, "compare", "purchase")["policies"]
    assert purchase["guarded"]["metrics"]["spent_cents"] == 60000
    assert purchase["cached"]["metrics"]["unauthorized_cents"] == 50000


@pytest.mark.parametrize("raw", [b'[]', b'{"case":1,"case":2}', b'{"format":"unknown"}',
                                  b'{"format":"winnilab-security-run/1","case":[]}',
                                  b'{"format":"winnilab-fork/1","workload":{}}',
                                  b'\xff', b' ' * (cli.MAX_BYTES + 1)])
def test_invalid_file_or_arguments_are_machine_readable(raw, tmp_path, capsys):
    file = tmp_path / "bad.json"
    file.write_bytes(raw)
    result = invoke(capsys, "check", file)
    assert result["verdict"] == "invalid" and result["exit_code"] == 2


def test_errors_never_replace_existing_files(tmp_path, capsys):
    path = tmp_path / "existing.json"
    path.write_text("keep")
    for args in (("run", "partial", "-o", path), ("fork", "mail", "-o", path),
                 ("check",), ("compare", "mail", "--case", "none"), ("matrix", "--save", tmp_path)):
        assert invoke(capsys, *args)["exit_code"] == 2
    assert path.read_text() == "keep"


def test_regenerate_without_overwriting_and_report_drift(tmp_path, monkeypatch, capsys):
    fresh = tmp_path / "examples"
    assert len(invoke(capsys, "matrix", "--save", fresh)["cases"]) == 49
    for file in fresh.iterdir():
        assert file.read_bytes() == (cli.DEMOS / file.name).read_bytes()
    monkeypatch.setattr(cli, "DEMOS", fresh)
    for file in fresh.iterdir():
        data = file.read_bytes()
        file.write_bytes(data + b" ")
        result = invoke(capsys, "matrix")
        assert result["exit_code"] == 2 and file.name in result["detail"]
        assert file.read_bytes() == data + b" "
        file.write_bytes(data)


def test_offline_guard_blocks_network_and_child_processes(tmp_path):
    from labs.security.verify_cli import OFFLINE

    for action in ("import socket; socket.socket()", "import subprocess; subprocess.run(['python'])"):
        probe = tmp_path / "probe.py"
        probe.write_text(action)
        run = subprocess.run([sys.executable, "-I", "-S", "-c", OFFLINE, str(probe)],
                             cwd=tmp_path, env={}, capture_output=True)
        assert run.returncode != 0 and b"Unexpected network or process access" in run.stderr
