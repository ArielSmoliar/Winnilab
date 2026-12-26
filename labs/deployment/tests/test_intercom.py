"""Fictional Intercom export projected into a private human-service replay."""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys

import pytest

from labs.deployment.importers import build, intercom
from labs.deployment.shadow import private


HERE = Path(intercom.__file__).parent


@pytest.fixture
def folder(tmp_path):
    return shutil.copytree(HERE / "example", tmp_path / "input")


def edit(folder, transform, filename="source.json"):
    path = folder / filename
    data = json.loads(path.read_bytes())
    transform(data)
    path.write_text(json.dumps(data))


def replay(folder):
    return build(folder, intercom.VERSION, intercom.events)


def evaluate(files):
    inputs = [files[k + ".json"] for k in ("plan", "training", "assignments")]
    token, _ = private.freeze(*inputs)
    report, summary = private.evaluate(*inputs, token, files["outcomes.json"], files["reviews.json"])
    return json.loads(report), summary


def test_hand_checked_replay(folder, monkeypatch):
    monkeypatch.setattr(socket, "socket", lambda *_: pytest.fail("unexpected network"))
    files = replay(folder)
    assert files == replay(folder)
    for name in ("timeline.json", "reconciliation.json", "outcomes.json"):
        assert files[name] == json.loads((HERE / "expected" / name).read_bytes())
    report, summary = evaluate(files)
    assert summary == {"assigned": 1, "unknown": 0, "status": "withhold"}
    row = report["segments"]["normal"]
    assert row["observed_rates"]["repeat_bp"]["count"] == 1
    assert row["verified_durable"]["n"] == 1 and row["verified_durable"]["count"] == 0
    assert row["observed"]["throughput"] == 1
    assert not report["rollout_authorized"]


def test_page_order_does_not_change_alias_or_totals(folder):
    before = replay(folder)

    def shuffle(data):
        root = data["conversations"][0]
        root["pages"].reverse()
        for page in root["pages"]:
            page["conversation_parts"].reverse()
        data["conversations"].reverse()

    edit(folder, shuffle)
    assert before == replay(folder)


def test_conflicting_duplicate_is_rejected(folder):
    edit(folder, lambda d: d["conversations"][0]["pages"][1]["conversation_parts"][0]
         .update(part_type="close"))
    with pytest.raises(ValueError):
        replay(folder)


@pytest.mark.parametrize("change", [
    lambda rows: rows[0]["pages"].pop(),
    lambda rows: rows[1].update(history_complete=False),
    lambda rows: rows[1].update(link_verified=False),
    lambda rows: rows[1].update(linked_to="orphan"),
    lambda rows: rows[0]["pages"][0]["conversation_parts"][2].update(turn_origin="unknown"),
    lambda rows: rows[0]["pages"][0]["conversation_parts"][1].update(redacted=True),
    lambda rows: rows[0]["pages"][0]["conversation_parts"][0].update(part_type="unknown"),
])
def test_incomplete_conversations_stay_in_denominator(folder, change):
    edit(folder, lambda d: change(d["conversations"]))
    files = replay(folder)
    counts = files["reconciliation.json"]
    assert counts["incomplete"] >= 1
    assert counts["source"] == counts["accepted"] + counts["excluded"] + counts["incomplete"]
    report, summary = evaluate(files)
    assert summary == {"assigned": 1, "unknown": 1, "status": "withhold"}
    assert report["assignments"][0]["durable"] is None


def test_no_remedy_inferred_from_reply_snooze_or_closure(folder):
    edit(folder, lambda d: d["cases"][0].update(remedy_evidence="unknown",
                                                resolution_minutes=None), "evidence.json")
    report, summary = evaluate(replay(folder))
    assert summary["unknown"] == 1
    assert report["segments"]["normal"]["observed"]["throughput"] == 0


def test_reopen_and_assignment_without_transfer(folder):
    def change(data):
        root = data["conversations"][0]
        root["pages"][0]["conversation_parts"][0]["handoff"] = False
        root["pages"][1]["conversation_parts"].append(
            dict(part_type="open", id="p8", created_at=1800253320))
        root["expected_parts"] += 1

    edit(folder, change)
    files = replay(folder)
    assert files["outcomes.json"]["cases"][0]["reopened"]
    assert files["reconciliation.json"]["transfers"] == 0
    assert [e["kind"] for e in files["timeline.json"]["events"]][-2] == "reopened"


@pytest.mark.parametrize("problem", ["missing", "unsupported", "none"])
def test_local_command_privacy(folder, tmp_path, problem):
    sentinel = "fictional-DO-NOT-EXPORT"

    def seed(data):
        part = data["conversations"][0]["pages"][0]["conversation_parts"][1]
        part["author"].update(id=sentinel, email=sentinel, name=sentinel)
        part.update(body=sentinel, attachments=[{"url": sentinel}], access_token=sentinel)
        if problem == "missing":
            del part["created_at"]
        elif problem == "unsupported":
            data["format"] = sentinel

    edit(folder, seed)
    before = {p.name: p.read_bytes() for p in folder.iterdir()}
    out = tmp_path / "output"
    result = subprocess.run([sys.executable, "-S", "-m", intercom.__name__, str(folder), str(out)],
                            env=dict(os.environ, PYTHONPATH="src"), capture_output=True, text=True)
    assert before == {p.name: p.read_bytes() for p in folder.iterdir()}
    logs = result.stdout + result.stderr
    assert sentinel not in logs and "fictional-refund" not in logs
    if problem == "none":
        assert result.returncode == 0
        for path in out.iterdir():
            content = path.read_text()
            assert sentinel not in content and "fictional-refund" not in content
    else:
        assert result.returncode == 2
        expected = "unsupported source version" if problem == "unsupported" else "missing or invalid required field"
        assert expected in logs.lower()


def test_admin_identity_does_not_prove_a_human_turn(folder):
    def change(data):
        part = data["conversations"][0]["pages"][0]["conversation_parts"][1]
        part["author"]["type"] = "admin"

    edit(folder, change)
    files = replay(folder)
    assert files["timeline.json"]["events"][1]["kind"] == "bot"
    assert files["assignments.json"]["cases"] == [
        dict(case_id="c-000016", arrival="2027-01-18T08:00+02:00",
             person_requested=False, segment="normal")
    ]


def test_cli_rejects_network_attempt_before_creating_output(folder, tmp_path):
    code = """import socket
from labs.deployment.importers import main, intercom
def attempt(data):
    socket.socket()
    raise AssertionError("socket unexpectedly created")
raise SystemExit(main(intercom.VERSION, attempt))
"""
    output = tmp_path / "no-output"
    result = subprocess.run([sys.executable, "-S", "-c", code, str(folder), str(output)],
                            env=dict(os.environ, PYTHONPATH="src"), capture_output=True, text=True)
    assert result.returncode == 2 and not output.exists()
    assert "Import rejected" in result.stderr
