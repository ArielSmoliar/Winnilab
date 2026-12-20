"""Pin imported evidence, causal order, service effects and the offline fork contract."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

import pytest

from evidence_lab import studio_replay as studio
from evidence_lab.incident import read
from evidence_lab.incident_cli import main
from winnilab import bundle

CASES = Path(__file__).resolve().parents[1] / "examples"


def paths(profile="studio"):
    return [CASES / profile / f"{name}.json" for name in ("trace", "ledger")]


def records(profile="studio"):
    return [read(path) for path in paths(profile)]


@pytest.mark.parametrize("profile,retry,unit,value,timeout", [
    ("studio", 3, "seats", 2, 50), ("incident", 2, "cents", 4800, 100),
])
def test_exact_effects_and_unchanged_prefix(profile, retry, unit, value, timeout):
    sources = records(profile)
    original = deepcopy(sources)
    result = studio.regression(*sources, m13=profile == "incident")
    assert sources == original
    assert result == read(CASES / profile / "regression.json")
    base, repair = result["baseline"], result["repair"]
    assert result["fidelity"] == "verified" and result["fault_activated"] is True
    assert result["first_dispute"]["event"] == "timeout-1"
    assert result["first_dispute"]["evidence"] == result["first_change"] == "commit-2"
    assert base["ledger"] == [
        dict(attempt=retry, at_ms=110, unit=unit, value=value, receipt="R-1"),
        dict(attempt=1, at_ms=560, unit=unit, value=value, receipt="R-2")]
    assert repair["ledger"] == base["ledger"][:1]
    assert base["events"] == result["timeline"]
    assert base["events"][:-1] == repair["events"][:-1]
    assert [row["id"] for row in base["events"]] == [
        "send-1", "timeout-1", "send-2", *(["timeout-2", "send-3"] if retry == 3 else []),
        "commit-1", f"success-{retry}", "commit-2"]
    assert repair["events"][-1]["source"] == "simulation"
    assert repair["events"][-1]["receipt"] == "R-1"
    assert result["checkpoint"]["clock_ms"] == timeout
    assert result["checkpoint"]["queue"][-1]["input"]["id"] == "commit-2"
    assert result["checkpoint"]["state"]["events"] == base["events"][:2]
    assert result["unchanged_sha256"] == sha256(bundle.canonical(base)).hexdigest()
    assert result["fresh_sha256"] == sha256(bundle.canonical(repair)).hexdigest()
    assert studio.status(result, "baseline") == 1
    assert studio.status(result, "repair") == 0


def test_correlate_authority_and_tied_attempts_in_import_order():
    trace, ledger = records()
    trace["operations"][0]["attempts"].reverse()
    late, success = ledger["operations"][1]["commits"]
    late["at_ms"] = success["at_ms"]
    result = studio.regression(trace, ledger)
    ledger["operations"][1]["commits"].reverse()
    assert result == studio.regression(trace, ledger)
    early, later, reply = result["repair"]["events"][-3:]
    assert [(r["kind"], r["receipt"]) for r in (early, later, reply)] == [
        ("commit", "R-2"), ("reuse", "R-2"), ("success", "R-2")]
    assert later["authority"] == reply["authority"] == dict(
        instruction_id="instruction-1", policy_id="policy-1", review_id="review-1",
        approval_id="approval-1")
    assert reply["source"] == "simulation"
    assert result["timeline"][-1]["receipt"] == "R-1"


def test_restore_existing_receipt_does_not_undo_previous_writes():
    inputs = records()
    result = studio.regression(*inputs, after="success-3")
    assert result["checkpoint"]["state"]["ledger"] == result["repair"]["ledger"]
    assert studio.status(result, "repair") == 0
    late = studio.regression(*inputs, after="commit-2")
    assert late["baseline"] == late["repair"]
    assert studio.status(late, "repair") == 1
    with pytest.raises(ValueError, match="event"):
        studio.regression(*inputs, after="not-present")


@pytest.mark.parametrize("mutation", ["missing", "incomplete", "value", "time", "link", "receipt"])
def test_unresolved_evidence_cannot_create_a_repair(mutation):
    trace, ledger = records()
    op = ledger["operations"][1]
    if mutation == "missing":
        ledger = None
    elif mutation == "incomplete":
        op["coverage"]["end_ms"] -= 1
    else:
        op["commits"][1].update({"value": {"value": 9}, "time": {"at_ms": 111},
                                 "link": {"attempt_id": None}, "receipt": {"receipt": "x"}}[mutation])
    result = studio.regression(trace, ledger)
    assert result["fidelity"] == "inconclusive" and result["observed"]["issues"]
    assert result["checkpoint"] is result["baseline"] is result["repair"] is None
    assert studio.status(result, "repair") == studio.status(result, "baseline") == 3


def test_no_fault_or_no_confirmation_does_not_pass():
    trace, ledger = records()
    control = studio.regression(trace, ledger, operation="operation-2")
    assert control["first_dispute"] is None
    assert control["fault_activated"] is False and studio.status(control, "repair") == 3
    trace["operations"][0]["attempts"].pop()
    ledger["operations"][1]["commits"].pop()
    single = studio.regression(trace, ledger)
    assert single["fault_activated"] and single["observed"]["verdict"] == "single"
    assert studio.status(single, "repair") == 3


def test_reject_drift_even_with_updated_digest_and_keep_errors_private(tmp_path, capsys):
    source = records()
    saved = studio.regression(*source)
    changed = deepcopy(saved)
    changed["repair"]["ledger"][0]["attempt"] = True
    changed["fresh_sha256"] = sha256(bundle.canonical(changed["repair"])).hexdigest()
    with pytest.raises(ValueError):
        studio.verify(changed, *source)
    with pytest.raises(ValueError):
        studio.verify(saved, *source, after="timeout-2")
    source[1]["operations"][1]["commits"][0]["at_ms"] += 1
    with pytest.raises(ValueError):
        studio.verify(saved, *source)
    secret = "https://private.example/token-DO-NOT-LOG"
    source[0]["metadata"] = dict(headers={"authorization": secret}, prompt=secret)
    source[0]["operations"][0]["attempts"][0]["policy_id"] = secret
    trace, out = tmp_path / "trace.json", tmp_path / "trial.json"
    trace.write_bytes(bundle.canonical(source[0]))
    args = [str(trace), str(paths()[1])]
    assert main(["fork", *args, "-o", str(out)]) == 0
    assert secret.encode() not in out.read_bytes()
    original = out.read_bytes()
    assert main(["fork", *args, "-o", str(out)]) == 2 and out.read_bytes() == original
    assert main(["replay", str(out), *args]) == 0
    assert main(["replay", str(out), *args, "--branch", "baseline"]) == 1
    out.write_bytes(bundle.canonical({**saved, secret: secret}))
    assert main(["replay", str(out), *args]) == 2
    assert main(["fork", *args, "--after", secret]) == 2
    assert main(["fork", *args, "--operation", secret]) == 2
    captured = capsys.readouterr()
    assert secret not in captured.out + captured.err


def test_detect_lost_pending_post_on_restore(monkeypatch):
    restore = studio.Scheduler.restore

    def lose_last(checkpoint):
        return restore(dict(checkpoint, queue=checkpoint["queue"][:-1]))

    monkeypatch.setattr(studio.Scheduler, "restore", lose_last)
    with pytest.raises(ValueError, match="unchanged fork"):
        studio.regression(*records())


def test_replay_without_network_subprocess_or_file_writes():
    # This audit hook lives only in the disposable test interpreter.
    script = """
import os
import sys
from evidence_lab.incident_cli import main
def guard(event, args):
    if event.startswith(("socket.", "subprocess.")) or event in ("os.system", "os.remove", "os.rename"):
        raise AssertionError(event)
    if event == "open" and args[2] & (os.O_CREAT | os.O_WRONLY | os.O_RDWR | os.O_TRUNC):
        raise AssertionError("unexpected write")
sys.addaudithook(guard)
sys.exit(main(sys.argv[1:]))
"""
    for profile in ("incident", "studio"):
        flags = ["--m13"] if profile == "incident" else []
        args = ["replay", *flags, CASES / profile / "regression.json", *paths(profile)]
        subprocess.run([sys.executable, "-B", "-c", script, *args], check=True, timeout=20)
