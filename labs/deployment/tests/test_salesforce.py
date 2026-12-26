"""Hand-checked Service Cloud case and independent shadow evidence."""
import json
from pathlib import Path
import shutil
import socket

import pytest

from labs.deployment.importers import build, main, salesforce
from labs.deployment.shadow import private


HERE = Path(salesforce.__file__).parent
SOURCE = HERE / "example"
REFERENCE = json.loads((HERE / "reference.json").read_text())
SECRET = "private-seed-357"


@pytest.fixture
def folder(tmp_path):
    return shutil.copytree(SOURCE, tmp_path / SECRET)


def edit(folder, change, name="source.json"):
    path = folder / name
    data = json.loads(path.read_bytes())
    change(data)
    path.write_text(json.dumps(data))


def replay(folder):
    return build(folder, salesforce.VERSION, salesforce.events)


def score(result):
    inputs = [result[name + ".json"] for name in ("plan", "training", "assignments")]
    token, _ = private.freeze(*inputs)
    report, summary = private.evaluate(*inputs, token, result["outcomes.json"], result["reviews.json"])
    return json.loads(report)["segments"]["normal"], summary


def test_one_clock_one_transfer_one_problem(monkeypatch):
    monkeypatch.setattr(socket, "socket", lambda *args: pytest.fail("unexpected network"))
    result = replay(SOURCE)
    assert result["timeline.json"]["events"] == REFERENCE["timeline"]
    counts = result["reconciliation.json"]
    for name, value in REFERENCE["reconciliation"].items():
        assert counts[name] == value
    assert result["assignments.json"]["cases"] == [REFERENCE["assignment"]]
    assert result["outcomes.json"]["cases"] == [REFERENCE["outcome"]]
    segment, summary = score(result)
    assert segment["verified_durable"]["n"] == summary["assigned"] == 1
    assert segment["verified_durable"]["count"] == 0
    assert segment["observed_rates"]["repeat_bp"]["count"] == 1
    assert segment["observed"]["wait_p95"] == 2


def test_reordered_export_and_retried_transfer(folder):
    first = replay(folder)
    edit(folder, lambda data: (data["history"].reverse(), data["cases"].reverse()))
    assert first == replay(folder) == replay(folder)
    edit(folder, lambda data: data["history"].append(next(row for row in data["history"] if row["Id"] == "h3")))
    repeated = replay(folder)
    assert repeated["timeline.json"] == first["timeline.json"]
    counts = repeated["reconciliation.json"]
    assert counts["source"] == 10 and counts["excluded"] == 2 and counts["duplicates"] == 1
    assert counts["transfers"] == 1


@pytest.mark.parametrize("change", [
    lambda data: data["cases"][1].update(parent_organization="org-b"),
    lambda data: data["cases"][1].update(same_problem=False),
    lambda data: data["cases"][1].update(ParentId="missing"),
    lambda data: data["history"][2].update(accessible=False),
    lambda data: data["history"][2].update(NewValue=None),
    lambda data: data["history"][4].update(NewValue="unmapped"),
    lambda data: data["milestones"][0].update(IsCompleted=False),
])
def test_incomplete_source_cannot_establish_durability(folder, change):
    edit(folder, change)
    result = replay(folder)
    counts = result["reconciliation.json"]
    assert counts["accepted"] + counts["excluded"] + counts["incomplete"] == counts["source"] == 9
    assert counts["incomplete"] and counts["unknown"] == 1
    assert score(result)[1] == dict(assigned=1, unknown=1, status="withhold")


def test_owner_display_without_id_is_unknown(folder):
    edit(folder, lambda data: data["history"].pop(2))
    result = replay(folder)
    counts = result["reconciliation.json"]
    assert counts["source"] == 8 and counts["incomplete"] == 1
    assert counts["transfers"] == 0 and counts["unknown"] == 1


def test_foreign_parent_cannot_be_joined(folder):
    edit(folder, lambda data: data["cases"][1].update(parent_organization="org-b"))
    result = replay(folder)
    assert result["reconciliation.json"]["repeats"] == 0
    assert "linked" not in [e["kind"] for e in result["timeline.json"]["events"]]


def test_milestone_and_closure_never_verify_a_remedy(folder):
    edit(folder, lambda data: data["cases"][0].update(resolution_minutes=None,
                                                       remedy_evidence="unknown"), "evidence.json")
    result = replay(folder)
    outcome = result["outcomes.json"]["cases"][0]
    assert outcome["resolution_minutes"] is None and outcome["remedy_evidence"] == "unknown"
    assert score(result)[1]["unknown"] == 1


def cli(folder, output):
    return main(salesforce.VERSION, salesforce.events, [str(folder), str(output)])


def test_cli_private_output_is_repeatable_and_source_unchanged(folder, tmp_path, capsys):
    def seed(data):
        data["cases"][0].update(SuppliedName=SECRET, ContactId=SECRET, SuppliedEmail=SECRET,
                                Subject=SECRET, Attachment=SECRET, access_token=SECRET)
        data["history"][1].update(NewValue=SECRET, OldValue=SECRET)

    edit(folder, seed)
    before = {p.name: p.read_bytes() for p in folder.iterdir()}
    copies = []
    for output in (tmp_path / "first", tmp_path / "second"):
        assert cli(folder, output) == 0
        out, err = capsys.readouterr()
        assert SECRET not in out + err
        assert json.loads(out) == REFERENCE["reconciliation"]
        copies.append({p.name: p.read_bytes() for p in output.iterdir()})
    assert copies[0] == copies[1]
    assert {p.name: p.read_bytes() for p in folder.iterdir()} == before
    for value in copies[0].values():
        assert all(v.encode() not in value for v in (SECRET, "case-a", "queue-refunds", "org-a"))


@pytest.mark.parametrize("change", [
    lambda data: data.update(format=SECRET),
    lambda data: data["cases"][0].pop("CreatedDate"),
    lambda data: data["cases"][0].update(CreatedDate="2027-01-18T06:00:00"),
    lambda data: data["history"][2].pop("NewValue"),
    lambda data: data["history"][2].update(CreatedDate="2027-01-18T06:00:00-0000"),
    lambda data: data["history"][2].update(Id=SECRET + "@"),
    lambda data: data["history"][2].update(accessible="true"),
    lambda data: data["milestones"][0].pop("CompletionDate"),
])
def test_invalid_projection_has_a_safe_diagnostic(folder, tmp_path, change, capsys):
    edit(folder, change)
    output = tmp_path / "result"
    assert cli(folder, output) == 2
    out, err = capsys.readouterr()
    assert "Import rejected" in err and SECRET not in out + err
    assert not output.exists()
