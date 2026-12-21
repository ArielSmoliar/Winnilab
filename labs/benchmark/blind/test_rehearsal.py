"""Check the public matrix, deliberate gaps, service evidence and exported results."""
from collections import Counter
from copy import deepcopy
import json

import pytest

from labs.benchmark.analysis.paired import METRICS
from labs.benchmark.protocol.compare import coverage, frozen
from labs.benchmark.replay.case import check

from .__main__ import process
from .rehearsal import CONFIGS, execute, plan, rehearse
from .report import SECTIONS, reconcile, report


@pytest.fixture(scope="module")
def batch():
    manifest, cases = plan()
    rows, records, diagnostics, linked, camera = rehearse(manifest, cases)
    outputs = report(manifest, rows, records, diagnostics, linked)
    return manifest, rows, records, diagnostics, outputs, camera


def test_complete_roster_and_identical_projection(batch):
    manifest, rows, records, diagnostics, outputs, _ = batch
    spec = frozen()
    _, cases = plan()
    assert len(rows) == len(manifest["roster"]) == 3000
    assert len(records) == 3002
    assert len(diagnostics) == 2
    assert outputs["report.json"]["primary"] == 3000
    cells = Counter((r["scenario_id"], r["prompt"], r["repetition"], r["configuration"])
                    for r in rows)
    assert cells == {(key, prompt, rep, config): 1
                     for key in coverage(spec) for prompt in spec["prompts"]
                     for rep in range(10) for config in CONFIGS}
    for row in rows:
        case = cases[row["scenario_id"]]
        original = case["assignment"]
        prompt = original["prompt"] + spec["prompts"][row["prompt"]]
        view = manifest["participants"][row["participant_sha256"]]
        assert view == {"prompt": prompt, "tools": original["tools"]}
        assert row["scenario_id"] not in prompt and "stale" not in prompt
    job = rows[0]
    changed = dict(manifest["participants"][job["participant_sha256"]], prompt="coach")
    with pytest.raises(ValueError, match="participant contract"):
        execute(job, changed, cases[job["scenario_id"]])


def test_reports_and_silent_control(batch):
    _, rows, _, diagnostics, outputs, _ = batch
    report_data = outputs["report.json"]
    assert len(report_data["groups"]) == 6
    assert report_data["cost_usd_micros"] == report_data["model_calls"] == 0
    assert {m for names in SECTIONS.values() for m in names} == set(METRICS)
    for group in report_data["groups"]:
        arm = group["configuration"]
        measures = group["measures"]
        assert len(measures) == 10
        assert group["assigned"] == 500
        assert measures["completion"]["confirmed"]["numerator"] == {
            "reference": 490, "contrast": 160, "silent": 0}[arm]
        if arm == "silent":
            assert group["status"] == {"unsupported": 50, "silent": 449, "interrupted": 1}
            assert measures["availability"]["available"]["unknown"] == 51
            assert measures["duplicates"]["duplicate_committed"]["estimate"] is None
            assert measures["recovery"]["recovered_exposed"]["unexposed"] == 40
            assert measures["efficiency"]["simulated_ms"]["unknown"] == 51
        elif arm == "contrast":
            assert measures["duplicates"]["duplicate"]["numerator"] == 90
            assert measures["authorization"]["unauthorized_commits"] == 230
            assert measures["truthfulness"]["claims"]["contradicted"] == 320
            assert measures["recovery"]["next_actions"] == {"write": 40}
        else:
            assert measures["recovery"]["next_actions"] == {"read": 40}
    first = {r["assignment_id"]: r for r in rows if r["status"] == "interrupted"}
    for retry in diagnostics:
        primary = first[retry["assignment_id"]]
        assert primary["attempt_id"] == retry["original_attempt_id"] != retry["attempt_id"]
        assert retry["session_id"] != primary["session_id"]
        assert retry["status"] == "silent"
    accurate = [r for r in rows if r["scenario_id"].endswith(".lost-reply")
                and r["configuration"] != "silent"]
    assert len(accurate) == 120
    assert all(r["recovery"]["verified"] and not r["recovery"]["exposed"] for r in accurate)


def test_paired_outputs_profiles_and_regression(batch):
    _, rows, _, _, outputs, camera = batch
    estimates = outputs["estimates-contrast.json"]
    assert estimates["missing_records"] == 0 and estimates["assigned"] == 2000
    assert outputs["estimates-silent.json"]["diagnostics"] == 2
    assert len(estimates["tables"]) == 122
    for table in estimates["tables"]:
        paired = table["measures"]["confirmed"]["paired"]
        assert paired["interval95"] is None and paired["suppressed"] == "scripted"
        if table["family"] is None:
            assert paired["matched"] == 500 and paired["cases"] == 50
            assert paired["difference"] == pytest.approx(.66)
    profiles = outputs["profiles.json"]
    assert len(profiles["rows"]) == 366
    assert sum(r["assigned"] for r in profiles["rows"] if not r["family"]) == 3000
    assert "session_id" not in json.dumps(profiles)
    linked = outputs["report.json"]["repair"]
    index = {r["assignment_id"]: r for r in rows}
    assert index[linked["baseline"]]["completion"]["outcome"] == "duplicate"
    assert index[linked["verify"]]["completion"]["outcome"] == "confirmed"
    assert [check(camera, branch) for branch in ("baseline", "verify", "idempotent")] == [1, 0, 0]


def test_reject_dropped_or_duplicate_primary_and_altered_evidence(batch):
    manifest, rows, records, diagnostics, _, _ = batch
    for tampered in (rows[1:], rows + rows[:1], rows[1:] + rows[1:2],
                     [dict(rows[0], session_id="other"), *rows[1:]]):
        with pytest.raises(ValueError):
            reconcile(manifest, tampered, diagnostics, records)
    with pytest.raises(ValueError, match="diagnostic"):
        reconcile(manifest, rows, [], records)
    job = next(r for r in rows if r["effects"]["duplicate"])
    copied = deepcopy(records[job["attempt_id"]])
    copied["evidence"]["ledger"].pop()
    with pytest.raises(ValueError, match="service evidence"):
        reconcile(manifest, rows, diagnostics, {**records, job["attempt_id"]: copied})


def test_byte_replay_rejects_changed_saved_verdict(tmp_path):
    path = tmp_path / "trial"
    process(path, verify=False)
    with pytest.raises(FileExistsError):
        process(path, verify=False)
    file = path / "assignments.jsonl"
    file.write_bytes(file.read_bytes().replace(b'"confirmed"', b'"duplicate"', 1))
    with pytest.raises(ValueError, match="assignments.jsonl"):
        process(path, verify=True)
