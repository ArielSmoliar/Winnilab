"""Hand-check the Zendesk ticket and audit projection, never a live endpoint."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import socket

import pytest

from labs.deployment.importers import build, main, zendesk
from labs.deployment.shadow import private

HERE = Path(zendesk.__file__).parent
REFERENCE = json.loads((HERE / "reference.json").read_bytes())


@pytest.fixture
def folder(tmp_path):
    return shutil.copytree(HERE / "example", tmp_path / "seeded-private-path")


def change(folder, edit, name="source"):
    path = folder / (name + ".json")
    data = json.loads(path.read_bytes())
    edit(data)
    path.write_text(json.dumps(data))


def convert(folder):
    return build(folder, zendesk.VERSION, zendesk.events)


def evaluate(files):
    known = [files[name + ".json"] for name in ("plan", "training", "assignments")]
    token, _ = private.freeze(*known)
    report, summary = private.evaluate(*known, token, files["outcomes.json"], files["reviews.json"])
    return json.loads(report)["segments"]["normal"], summary


def test_solved_then_linked_refund(folder, monkeypatch):
    monkeypatch.setattr(socket, "socket", lambda *_: pytest.fail("unexpected transport"))
    files = convert(folder)
    assert files == convert(folder)
    assert files["timeline.json"]["events"] == REFERENCE["timeline"]
    assert files["outcomes.json"]["cases"] == [REFERENCE["outcome"]]
    totals = files["reconciliation.json"]
    assert REFERENCE["reconciliation"].items() <= totals.items()
    segment, summary = evaluate(files)
    assert summary["assigned"] == segment["holdout_n"] == 1
    assert REFERENCE["durable"].items() <= segment["verified_durable"].items()
    assert REFERENCE["repeat"].items() <= segment["observed_rates"]["repeat_bp"].items()


def test_permuted_tickets_and_audits_with_retried_page(folder):
    def shuffle(data):
        data["tickets"].reverse()
        data["pages"].reverse()
        for page in data["pages"]:
            page["audits"].reverse()
    before = convert(folder)
    change(folder, shuffle)
    assert convert(folder) == before
    change(folder, lambda d: d["pages"].append(deepcopy(d["pages"][-1])))
    after = convert(folder)
    counts = after.pop("reconciliation.json")
    assert counts["source"] == counts["accepted"] + counts["excluded"] + counts["incomplete"] == 12
    assert counts["duplicates"] == 4 and counts["excluded"] == 5
    before.pop("reconciliation.json")
    assert after == before


@pytest.mark.parametrize("missing", ["link", "child", "ledger", "ambiguous"])
def test_missing_evidence_withholds(folder, missing):
    def edit(data):
        if missing == "child":
            data["tickets"].pop()
        elif missing == "link":
            data["tickets"][0]["followup_ids"] = []
        elif missing == "ambiguous":
            data["tickets"].append(dict(id=80400, created_at="2027-01-18T07:00:00Z",
                                        followup_ids=[80302]))
        else:
            data["cases"][0].update(remedy_evidence="unknown", resolution_minutes=None)
    change(folder, edit, "evidence" if missing == "ledger" else "source")
    files = convert(folder)
    totals = files["reconciliation.json"]
    assert totals["source"] == totals["accepted"] + totals["excluded"] + totals["incomplete"]
    assert totals["unknown"] == 1
    segment, summary = evaluate(files)
    assert summary == dict(assigned=1, status="withhold", unknown=1)
    assert segment["verified_durable"]["count"] == 0


def test_reopen_is_distinct_from_linked_followup(folder):
    def edit(data):
        data["tickets"] = [dict(id=80301, created_at="2027-01-18T06:00:00Z", followup_ids=[])]
        data["pages"][1]["audits"][-1]["events"][0]["value"] = "open"
    change(folder, edit)
    files = convert(folder)
    outcome, = files["outcomes.json"]["cases"]
    assert outcome["reopened"] and not outcome["repeat"]
    assert files["timeline.json"]["events"][-1]["kind"] == "reopened"
    assert evaluate(files)[0]["verified_durable"]["count"] == 0


@pytest.mark.parametrize("failure", [None, "version", "field", "conflict", "time"])
def test_offline_cli_redacts_input_and_diagnostics(tmp_path, folder, failure, capsys, monkeypatch):
    def edit(data):
        data.update(token="seeded-token")
        data["tickets"][0].update(requester_id=900090001, name="seeded-name",
                                  email="seeded@example.invalid")
        audits = data["pages"][0]["audits"]
        audits[-1]["events"][0].update(body="seeded-text", attachments=[dict(url="seeded-url")])
        if failure == "version":
            data.update(format="seeded-version")
        elif failure == "field":
            audits[0].pop("created_at")
        elif failure == "conflict":
            repeated = deepcopy(audits[0])
            repeated["events"][0]["value"] = "open"
            audits.append(repeated)
        elif failure == "time":
            audits[0]["created_at"] = "seeded-time"
    change(folder, edit)
    previous = {p.name: p.read_bytes() for p in folder.iterdir()}
    dest = tmp_path / "output"
    monkeypatch.setattr(socket, "socket", lambda *_: pytest.fail("unexpected transport"))
    code = main(zendesk.VERSION, zendesk.events, [folder, dest])
    out, err = capsys.readouterr()
    assert {p.name: p.read_bytes() for p in folder.iterdir()} == previous
    if failure:
        assert code == 2 and not out and not dest.exists()
        assert ("unsupported source version" if failure == "version" else "required field") in err
    else:
        assert code == 0 and not err
        assert json.loads((dest / "timeline.json").read_bytes())["events"] == REFERENCE["timeline"]
    emitted = (out + err).encode() + b"".join(p.read_bytes() for p in dest.glob("*.json"))
    for marker in (b"seeded", b"900090001", b"80301", b"80302", b"example.invalid"):
        assert marker not in emitted


def test_followup_after_seven_days_excluded(folder):
    change(folder, lambda d: d["tickets"][1].update(created_at="2027-01-25T06:10:01Z"))
    files = convert(folder)
    totals = files["reconciliation.json"]
    assert totals["repeats"] == 0 and totals["excluded"] == 2 and totals["accepted"] == 6
    assert evaluate(files)[0]["verified_durable"]["count"] == 1


def test_first_assignment_is_not_a_transfer(folder):
    change(folder, lambda d: d["pages"][0]["audits"][1]["events"][0].update(previous_value=None))
    files = convert(folder)
    assert files["timeline.json"]["events"][2]["kind"] == "assigned"
    assert files["reconciliation.json"]["transfers"] == 0
    assert not files["outcomes.json"]["cases"][0]["escalated"]
