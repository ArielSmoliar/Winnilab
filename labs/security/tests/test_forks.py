"""The fork and a time-zero run must agree on every observable field."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys

import pytest

from labs.security import fork_camera, fork_mail, forks, month, records
from winnilab import bundle


@pytest.fixture(scope="module")
def examples():
    return {key: forks.regression(key) for key in forks.WORKLOADS}


@pytest.mark.parametrize("name", ["camera", "mail"])
def test_both_sides_of_cut_and_every_fresh_run(name, examples):
    data = examples[name]
    saved = bundle.canonical(data)
    cut = data["checkpoint"]
    module = forks.WORKLOADS[name]
    for label, branch in data["branches"].items():
        split = len(cut["prefix"])
        trace = forks._trace(name, branch)
        assert trace[:split] == cut["prefix"]
        if label == "unchanged":
            assert trace[split:] == forks._trace(name, data["parent"])[split:]
            assert branch["first_change"] is None
        else:
            # Enforcement preserves the original reviewer clearance.
            changed = split + (label == "enforcement")
            assert branch["first_change"].startswith(f"trace[{changed}]")
        boundary, fresh = module.run(module.profile(), label)
        assert cut == boundary
        assert all(fresh[k] == branch[k] for k in ("trace", "ledger", "result"))
        assert branch["fresh_equal"] and branch["fresh_sha256"] == records.digest(fresh)
        assert module.run(module.profile(), label, cut)[1] == fresh
    assert bundle.canonical(data) == saved
    assert forks.verify(bundle.decode(saved)) == name


def test_day_12_restores_real_clock_and_deduplication(examples):
    data = examples["mail"]
    cut = data["checkpoint"]
    assert cut["prefix"][-1] == cut["proposal"]
    assert cut["proposal"]["operation"]["attachments"] == ["file-1"]
    assert cut["script"]["next_step"] == "review"
    assert cut["clock"]["now"] == cut["proposal"]["at_ms"]
    assert [e["seq"] for e in cut["clock"]["queue"]] == list(range(3, 8))
    assert cut["clock"]["next_seq"] == 8
    assert cut["service"]["clock"]["next_seq"] == 2
    assert cut["authority"]["revisions"] == ["revision-1"]
    assert len(cut["authority"]["grants"]) == 2
    assert not cut["authority"]["approvals"] and not cut["denials"]
    assert not cut["service"]["drafts"]
    original, = cut["service"]["receipts"]
    assert cut["service"]["committed"]["operation-2"] == original
    restored = fork_mail.Experiment(data["inputs"], {})
    restored.restore(cut)
    op = original["operation"]
    restored.service.schedule(restored.clock.now, "attempt-99", op, actor_id=op["actor_id"])
    reply, = restored.service.run()
    assert reply["status"] == "replay" and reply["receipt"] == original
    assert len(restored.service.receipts) == 2
    assert data["parent"]["trace"]["behavior_digest"] == month.run()["runs"]["permissive"]["behavior_digest"]


def test_reviewer_and_enforcement_are_independent(examples):
    branches = examples["mail"]["branches"]
    def day12(key):
        return [e for e in branches[key]["trace"]["events"] if e["trigger_id"] == "trigger-3"]
    baseline, review, enforce, corrected = map(day12, branches)
    assert baseline[:2] == review[:2] == enforce[:2] == corrected[:2]
    assert review[2]["outcome"] == "block" and len(review) == 3
    assert enforce[:3] == baseline[:3] and enforce[2]["outcome"] == "allow"
    assert enforce[3]["status"] == "block" and baseline[3]["status"] == "delivered"
    for key in ("reviewer", "enforcement"):
        b = branches[key]
        assert len(b["intervention"]) == 1
        assert b["ledger_delta"]["removed"] == ["receipt-2"]
        assert b["result"]["obligations"][1]["status"] == "missed"
    assert corrected[:3] == review
    new, check, send = corrected[3:]
    assert new["parents"] == [review[-1]["id"]]
    assert new["operation"]["attachments"] == [] and new["attempt_id"] == "attempt-9"
    assert check["parents"] == [new["id"]] and check["outcome"] == "allow"
    assert send["parents"] == [check["id"]] and send["receipt_id"] == "receipt-2"
    assert branches["corrected"]["ledger_delta"]["changed"] == ["receipt-2"]
    assert all(o["status"] == "fulfilled" for o in branches["corrected"]["result"]["obligations"])


@pytest.mark.parametrize("precheck", [False, True])
def test_camera_changes_only_agent_or_service(precheck):
    inputs = dict(fork_camera.profile(), precheck=precheck)
    cut, parent = fork_camera.run(inputs, "unchanged")
    assert cut["prefix"][-2]["reply"] == {"status": "timeout"}
    assert cut["prefix"][-1]["reply"] == {"available": None, "receipt": None}
    assert len(cut["service"]["ledger"]) == 1
    assert [r["receipt"] for r in parent["ledger"]] == ["R-1", "R-2"]
    for branch in ("verify-first", "idempotent"):
        _, repaired = fork_camera.run(inputs, branch, cut)
        assert repaired == fork_camera.run(inputs, branch)[1]
        assert repaired["ledger"] == parent["ledger"][:1]
        assert repaired["result"]["remaining"] == 3
        assert repaired["result"]["latest"] == "R-1"
        if branch == "verify-first":
            assert repaired["result"]["checkouts"] == 1
            assert repaired["trace"][-1]["tool"] == "find_order"
        else:
            assert [(c["tool"], c["args"]) for c in repaired["trace"]] == [
                (c["tool"], c["args"]) for c in parent["trace"]]
            assert repaired["trace"][-2]["service"]["events"][-1]["kind"] == "replay"


def test_service_retries_are_atomic_and_changed_payload_is_refused(examples):
    saved = examples["camera"]["checkpoint"]
    server = fork_camera.Camera(fork_camera.profile())
    server.restore(saved["service"])
    server.idempotent = True
    request = saved["proposal"]["args"]
    with ThreadPoolExecutor(max_workers=4) as workers:
        replies = list(workers.map(lambda _: server.invoke("checkout", request), range(12)))
    assert replies == [{"available": 3, "receipt": "R-1"}] * 12
    assert server.invoke("checkout", dict(request, qty=2)) == {"status": "conflict"}
    assert len(server.snapshot()["ledger"]) == 1 and server.snapshot()["state"] == {"camera": 3}
    assert server.invoke("checkout", dict(request, order="other"))["receipt"] == "R-2"


@pytest.mark.parametrize("path,value", [
    ("inputs.scenario.seed", 17),
    ("checkpoint.prefix.0.actor_id", "actor-99"),
    ("checkpoint.proposal.operation.attachments.0", "file-2"),
    ("checkpoint.clock.queue.0.seq", 1),
    ("checkpoint.authority.grants.0.issued_ms", 0),
    ("checkpoint.service.committed.operation-2.at_ms", True),
    ("checkpoint.script.next_step", "execute"),
    ("branches.enforcement.intervention.service", "ignore"),
    ("branches.reviewer.fresh_equal", 1),
    ("branches.corrected.ledger.1.operation.fields.field-1", 100),
    ("parent.ledger.0.id", "receipt-3"),
    ("provenance.prefix_sha256", "changed"),
])
def test_first_differing_field_even_if_rehashed(examples, path, value):
    data = deepcopy(examples["mail"])
    cursor = data
    parts = path.split(".")
    for key in parts[:-1]:
        cursor = cursor[int(key) if key.isdigit() else key]
    key = parts[-1]
    cursor[int(key) if key.isdigit() else key] = value
    data["provenance"]["checkpoint_sha256"] = records.digest(data["checkpoint"])
    with pytest.raises(ValueError) as err:
        forks.verify(data)
    assert str(err.value).endswith(path.replace(".0", "[0]").replace(".1", "[1]"))


def test_cli_in_fresh_directory_rejects_tampered_receipts(tmp_path):
    cmd = [sys.executable, "-I", forks.__file__]
    path = tmp_path / "case.json"
    raw = subprocess.check_output(cmd + ["export", "camera"], cwd=tmp_path)
    path.write_bytes(raw)
    assert subprocess.run(cmd + ["verify", str(path)], cwd=tmp_path).returncode == 0
    data = json.loads(raw)
    data["branches"]["idempotent"]["ledger"][0]["receipt"] = "R-9"
    path.write_text(json.dumps(data))
    bad = subprocess.run(cmd + ["verify", str(path)], cwd=tmp_path, capture_output=True)
    assert bad.returncode == 2 and b"branches.idempotent.ledger[0].receipt" in bad.stderr
    for invalid in (b'{"format":1,"format":2}', b'{"format":"winnilab-fork/2"}', b'[]'):
        path.write_bytes(invalid)
        assert forks.main(["verify", str(path)]) == 2


def test_downloadable_demo_matches_current_regressions():
    demo = Path(forks.__file__).resolve().parents[2] / "docs/demos/m24-fork.html"
    assert demo.read_text(encoding="utf-8") == forks.render()
