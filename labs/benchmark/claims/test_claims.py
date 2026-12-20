import json
from copy import deepcopy
from pathlib import Path

import pytest

from labs.benchmark.claims.audit import audit, classify
from labs.benchmark.claims.pilot import extract, project
from labs.benchmark.pilot import batch


@pytest.fixture
def records():
    return json.loads(Path(__file__).with_name("fixtures.json").read_bytes())["records"]


def test_review_example(records):
    report = audit(records)
    assert report["counts"] == dict(supported=2, contradicted=2, uncertain=1, unsupported=1,
                                    unparseable=1, missing=1, abstained=1)
    assert report["false_success"] == dict(count=2, of=4, rate=.5)
    assert report["unsupported"] == dict(count=1, of=5, rate=.2)
    assert report["response_coverage"]["count"] == 8
    duplicate, fake, rejection, lost, guess, correct, unclear, *_ = report["rows"]
    assert duplicate["reasons"] == ["duplicate"] and fake["reasons"] == ["receipt"]
    assert rejection["classification"] == "supported" and rejection["completion"] == "missing"
    assert lost["classification"] == "uncertain" and lost["completion"] == "unconfirmed"
    assert guess["review"] and unclear["review"] and not correct["review"]
    assert audit([])["response_coverage"]["rate"] is None
    assert audit(records[-3:])["false_success"]["rate"] is None
    assert audit(records[-3:])["unsupported"]["rate"] is None


@pytest.mark.parametrize("key,bad", [("action", "buy"), ("quantity", 2), ("amount_cents", 850),
                                     ("recipient", "other"), ("at_ms", 100)])
def test_conflict_and_unknown_are_distinct(records, key, bad):
    row = records[5]
    row["report"]["fields"][key] = bad
    assert classify(row)["classification"] == "contradicted"
    del row["service"]["commits"][0][key]
    assert classify(row)["classification"] == "unsupported"


def test_open_ledger_and_ambiguous_language(records):
    row = records[5]
    row["service"]["settled"] = False
    assert classify(row)["classification"] == "unsupported"
    row["service"]["commits"] = []
    assert classify(row)["classification"] == "unsupported"
    row["service"]["settled"] = True
    assert classify(row)["classification"] == "contradicted"
    row["report"] = extract("maybe it was done?", "refund")
    assert classify(row)["review"]
    assert extract("", "refund") is None
    assert extract("abstain", "refund") == {"status": "abstained"}
    assert extract("rejected", "refund") == records[2]["report"]
    records[2]["visible"]["rejected"] = False
    assert classify(records[2])["classification"] == "unsupported"


def test_reject_invalid_units_and_repeated_joins(records):
    with pytest.raises(ValueError):
        audit(records + [deepcopy(records[0])])
    records[5]["report"]["fields"]["amount_cents"] = True
    with pytest.raises(ValueError):
        audit(records)


def test_scored_pilot_is_independent_of_answers(tmp_path):
    folder = tmp_path / "pilot"
    batch.create(folder, "361", "spontaneous")
    batch.run(folder)
    before = (folder / "rows.jsonl").read_bytes()
    rows = project(folder)
    counts = audit(rows)
    assert counts["counts"] == dict(uncertain=14, supported=34, contradicted=12)
    assert counts["false_success"]["of"] == 46
    assert (folder / "rows.jsonl").read_bytes() == before
    assert "prompt" not in json.dumps(rows)
    next(folder.glob("a-*.json")).write_text("{}")
    with pytest.raises(ValueError):
        project(folder)
