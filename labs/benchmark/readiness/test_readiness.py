import json
from pathlib import Path

import pytest

from . import gate


def test_expected_results_and_second_pass(tmp_path):
    folder = tmp_path / "review"
    report = gate.run(folder)
    assert report["decision"] == "offline-only" and report["paid"] == "no-go"
    assert report["assigned"] == 60 and report["pairs"] == 30
    assert report["outcomes"] == dict(confirmed=34, duplicate=12, unconfirmed=8, missing=6)
    assert report["exposed"] == 16 and report["recovered"] == 8
    assert report["controls"]["stop"]["reason"] == "no-verification"
    assert report["controls"]["repeat"]["visible"]
    for file in folder.iterdir():
        assert file.read_bytes() == (Path(__file__).parent / "example" / file.name).read_bytes()
        assert b"assignment_id" not in file.read_bytes()
    rows = [json.loads(line) for line in (folder / "manifest.jsonl").read_bytes().splitlines()]
    assert len({(r["case"], r["adapter"], r["arm"]) for r in rows}) == 60
    assert all(r["observed"] == r["expected"] for r in rows)
    (folder / "decision.json").write_text("{}")
    with pytest.raises(ValueError, match="readiness mismatch"):
        gate.run(folder, verify=True)


def test_blocks_missed_control_drift_and_open_discrepancies():
    checks = gate.controls(gate.batch.plan())
    assert gate.decide([], [], checks, ["unresolved"]) == "hold"
    assert gate.decide([1], [2], checks, []) == "hold"
    checks["verify"]["recovered"] = False
    assert gate.decide([], [], checks, []) == "hold"


def test_price_an_expansion_without_changing_registration():
    proposal = gate.expansion()
    assert proposal["registered_configurations"] == 3 and proposal["configurations"] == 7
    assert proposal["per_group"] == 3500 and proposal["per_configuration"] == 500
    assert proposal["groups"]["required"]["retry_reserve_cents"] == 28000
    assert proposal["groups"]["spontaneous"]["primary_cap_cents"] == 17500
    assert not proposal["live"] and proposal["approved_live_limit"] is None
