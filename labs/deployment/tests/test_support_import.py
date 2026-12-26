"""Cross-record invariants independent of any vendor's source fields."""
from datetime import datetime, timedelta
import json
from pathlib import Path
import shutil
import socket

import pytest

from labs.deployment import importers
from labs.deployment.importers import Event
from labs.deployment.shadow import private

START = datetime.fromisoformat("2027-01-18T06:00:15Z")
VERSION = "test/1"


@pytest.fixture
def batch(tmp_path):
    sample = Path(private.__file__).parent / "examples" / "passing"
    for name in ("plan.json", "training.json"):
        shutil.copyfile(sample / name, tmp_path / name)
    data = dict(workspace="lab-a", cases=[])
    for i, name in enumerate(("root-a", "root-b"), start=16):
        data["cases"].append(dict(ticket=name, case_id=f"c-{i:06d}", segment="normal",
                                  person_requested=False, review="report-status", workers=1,
                                  staff_minutes=10, wait_minutes=0, touches=1, resolution_minutes=10,
                                  follow_up="complete", remedy_evidence="service-ledger"))
    (tmp_path / "evidence.json").write_text(json.dumps(data))
    (tmp_path / "source.json").write_text(json.dumps(dict(workspace="lab-a", format=VERSION)))
    return tmp_path


def parse(_):
    return [Event("a", "root-a", START, "opened"), Event("b", "root-b", START, "opened")]


def build(batch, *events):
    return importers.build(batch, VERSION, lambda d: events + tuple(parse(d)))


def test_nested_links_and_exclusive_ownership(batch):
    # Source order and ticket order differ. Retrying an event cannot double-count it.
    handoff = Event("handoff", "child", START + timedelta(hours=2), "transfer")
    rows = [Event("second", "second", START + timedelta(hours=3), "linked", "child"),
            handoff, Event("child", "child", START + timedelta(hours=1), "linked", "root-a"),
            handoff, Event("partial", "second", START + timedelta(hours=4), "incomplete")]
    files = build(batch, *rows)
    assert files == build(batch, *reversed(rows))
    assert files["reconciliation.json"] == dict(source=7, accepted=5, incomplete=1, excluded=1,
                                                duplicates=1, transfers=1, repeats=1,
                                                problems=2, unknown=1)
    first, second = files["outcomes.json"]["cases"]
    assert first["repeat"] and first["escalated"] and first["follow_up"] == "missing"
    assert not second["repeat"] and not second["escalated"] and second["follow_up"] == "complete"
    assert files["assignments.json"]["cases"][0]["arrival"] == "2027-01-18T08:00+02:00"
    assert files["timeline.json"]["events"][0]["at"] == "2027-01-18T08:00:15+02:00"
    assert "root-a" not in json.dumps(files)


@pytest.mark.parametrize("extra", [
    [Event("x", "child", START, "linked", "missing")],
    [Event("x", "x", START, "linked", "y"), Event("y", "y", START, "linked", "x")],
    [Event("x", "child", START - timedelta(seconds=1), "linked", "root-a")],
    [Event("x", "other", START, "opened")],
])
def test_unattributed_history_withholds_entire_batch(batch, extra):
    result = build(batch, *extra)
    counts = result["reconciliation.json"]
    assert counts["incomplete"] == len(extra) and counts["unknown"] == counts["problems"] == 2
    assert counts["repeats"] == 0


def test_window_is_anchored_to_original_remedy(batch):
    edge = START + timedelta(days=7, minutes=10)
    result = build(batch, Event("r", "root-a", edge, "repeat"),
                   Event("s", "root-b", edge + timedelta(seconds=1), "repeat"))
    assert [r["repeat"] for r in result["outcomes.json"]["cases"]] == [True, False]
    assert result["reconciliation.json"]["excluded"] == 1


@pytest.mark.parametrize("event", [
    Event("a", "root-a", START, "closed"),
    Event("extra", "root-a", START, "opened"),
    Event("extra", "root-a", START.replace(tzinfo=None), "pending"),
    Event("extra", "root-a", START, "unapproved"),
    Event("extra", "root-a", START, "updated", "root-b"),
])
def test_invalid_events_stop_import(batch, event):
    with pytest.raises(ValueError):
        build(batch, event)


@pytest.mark.parametrize("filename", ["source", "evidence", "training"])
def test_mixed_workspaces_never_materialize(batch, filename, capsys):
    path = batch / (filename + ".json")
    data = json.loads(path.read_bytes())
    data["workspace"] = "private-marker"
    path.write_text(json.dumps(data))
    output = batch / "out"
    assert importers.main(VERSION, parse, [batch, output]) == 2
    stdout, stderr = capsys.readouterr()
    assert not output.exists() and not stdout and "private-marker" not in stderr


def test_cli_guard_blocks_socket_and_rejects_reused_destination(batch, capsys):
    def prohibited(_):
        raise PermissionError("private-marker")
    with pytest.raises(PermissionError):
        importers.offline("socket.__new__", (socket.socket,))
    output = batch / "out"
    assert importers.main(VERSION, prohibited, [batch, output]) == 2
    assert not output.exists() and "private-marker" not in capsys.readouterr().err
    assert importers.main(VERSION, parse, [batch, output]) == 0
    assert importers.main(VERSION, parse, [batch, output]) == 2
