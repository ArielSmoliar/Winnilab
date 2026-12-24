"""Exercise both new exports through the same offline operator boundary."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from labs.deployment.shadow import private
from labs.deployment.shadow.private.__main__ import main, run


EXAMPLES = Path(private.__file__).parent / "examples"
PASS = EXAMPLES / "passing"


def change(folder, name, edit):
    target = folder / (name + ".json")
    data = json.loads(target.read_bytes())
    edit(data)
    target.write_text(json.dumps(data))


@pytest.fixture
def folder(tmp_path):
    return shutil.copytree(PASS, tmp_path / "private-seeded-identifier")


@pytest.mark.parametrize("name, status, unknown, wait, staff", [
    ("passing", "within-margins", 0, 1, 5),
    ("drift", "withhold", 1, 10, 100),
])
def test_reproduction(tmp_path, name, status, unknown, wait, staff):
    src = EXAMPLES / name
    token = run("freeze", src)
    out = tmp_path / "output"
    seal = run("evaluate", src, token, out)
    assert seal == run("verify", src, token, out)
    result = json.loads((out / "report.json").read_bytes())
    summary = (out / "summary.json").read_bytes()
    assert json.loads(summary) == dict(assigned=15, unknown=unknown, status=status)
    assert not any(secret in summary for secret in (b"lab-a", b"approval-", b"c-000", b"review"))
    assert not result["rollout_authorized"] and result["route"] == "human-only"
    assert result["ai_effects"] == "unmeasured"
    assert len(result["assignments"]) == 15
    row = result["segments"]["normal"]
    assert row["error"]["wait_p95"] == wait and row["error"]["staff_minutes"] == staff
    assert row["observed"]["repeat_bp"] == 1000 and row["error"]["service_miss_bp"] == 0
    assert row["verified_durable"]["n"] == 10 and row["missing_follow_up"] == unknown
    assert row["agreement"]["count"] == 10
    drill = result["built_in_rollback"]
    assert drill["blocked"] == 1 and drill["outbound_writes"] == 0 and drill["human_only_after_stop"] == 1


def test_sealed_split_and_policy_inputs(folder, monkeypatch):
    expected = run("freeze", folder)
    for name in ("outcomes", "reviews"):
        (folder / (name + ".json")).unlink()
    calls = []

    def policy(read):
        with pytest.raises(KeyError):
            read("apply-remedy")
        ticket, rules = read("read-ticket"), read("search-policy")
        assert ticket == {"person_requested": False}
        assert set(rules) == {"drafts"}
        calls.append(ticket)
        return "report-status" if rules["drafts"] else "specialist-review"

    monkeypatch.setattr(private, "suggest", policy)
    run("validate", folder)
    assert run("freeze", folder) == expected and len(calls) == 30
    monkeypatch.setattr(private, "suggest", lambda read: read("apply-remedy"))
    assert main(["freeze", str(folder)]) == 2


@pytest.mark.parametrize("file, edit", [
    ("plan", lambda p: p.pop("authorization")),
    ("plan", lambda p: p.update(expires="2001-01-01")),
    ("plan", lambda p: p["baseline"].update(authorized_use="unapproved")),
    ("plan", lambda p: p["allowed_fields"].remove("repeat")),
    ("plan", lambda p: p["baseline"].update(holdout_start="2027-01-11")),
    ("assignments", lambda p: p["cases"][0].update(case_id="c-000001")),
    ("assignments", lambda p: p["cases"][0].update(review="report-status")),
    ("assignments", lambda p: p["cases"][0].update(arrival="2027-01-18T08:00-01:00")),
    ("training", lambda p: p.update(workspace="lab-b")),
    ("training", lambda p: p["cases"][0].update(remedy_evidence="closed")),
    ("training", lambda p: p["cases"][0].update(remedy_evidence="unknown")),
    ("training", lambda p: p["cases"][0].update(message="secret-token")),
])
def test_reject_at_freeze(folder, file, edit, capsys):
    change(folder, file, edit)
    assert main(["freeze", str(folder)]) == 2
    out, err = capsys.readouterr()
    assert not out and "private-seeded-identifier" not in err and "secret-token" not in err


@pytest.mark.parametrize("file, edit", [
    ("plan", lambda p: p.update(minimum_agreement_percent=80)),
    ("training", lambda p: p["cases"][0].update(staff_minutes=7)),
    ("assignments", lambda p: p["cases"][0].update(person_requested=True)),
    ("outcomes", lambda p: p["cases"].pop()),
    ("outcomes", lambda p: p["cases"].append(p["cases"][0])),
    ("outcomes", lambda p: p.update(workspace="lab-b")),
    ("reviews", lambda p: p.update(workspace="lab-b")),
    ("reviews", lambda p: p["cases"][0].update(review="specialist-review")),
    ("reviews", lambda p: p["cases"][0].update(review="secret-token")),
])
def test_reject_at_evaluation(folder, tmp_path, file, edit, capsys):
    token = run("freeze", folder)
    change(folder, file, edit)
    target = tmp_path / "out"
    assert main(["evaluate", str(folder), token, str(target)]) == 2
    assert not target.exists()
    out, err = capsys.readouterr()
    assert not out and "secret-token" not in err


def test_unknowns_and_late_service(folder, tmp_path):
    def incomplete(data):
        data["cases"][0].update(remedy_evidence="unknown", resolution_minutes=None)
        data["cases"][1].update(repeat=False)
    change(folder, "outcomes", incomplete)
    change(folder, "reviews", lambda p: p["cases"][0].update(review=None))
    out = tmp_path / "report"
    run("evaluate", folder, run("freeze", folder), out)
    result = json.loads((out / "report.json").read_bytes())
    row = result["segments"]["normal"]
    assert result["summary"] == dict(assigned=15, unknown=1, status="withhold")
    assert row["missing_review_or_advice"] == 1
    assert row["error"]["repeat_bp"] == -1000 and row["error"]["service_miss_bp"] == 1000
    assert {"repeat_bp", "service_miss_bp", "incomplete-follow-up"} <= set(row["discrepancies"])


@pytest.mark.parametrize("tamper", ["summary", "report", "reviews", "outcomes", "extra", "symlink"])
def test_reject_altered_evidence(folder, tmp_path, tamper):
    token = run("freeze", folder)
    output = tmp_path / "evidence"
    run("evaluate", folder, token, output)
    assert main(["evaluate", str(folder), token, str(output)]) == 2
    if tamper == "reviews":
        change(folder, tamper, lambda p: p["cases"][0].update(review=None))
    elif tamper == "outcomes":
        change(folder, tamper, lambda p: p["cases"][0].update(touches=2))
    elif tamper == "symlink":
        target = output / "summary.json"
        target.rename(tmp_path / "file")
        target.symlink_to(tmp_path / "file")
    else:
        (output / (tamper + ".json")).write_text("{}")
    assert main(["verify", str(folder), token, str(output)]) == 2


def test_process_denies_socket_before_creation():
    code = """import sys, socket
sys.path.insert(0,'src')
from labs.deployment.shadow.private.__main__ import offline
sys.addaudithook(offline)
try:
    socket.socket()
except PermissionError:
    sys.exit(0)
sys.exit(1)
"""
    subprocess.run([sys.executable, "-S", "-c", code], check=True)
