"""Keep the second calculation independent of the saved numerators."""
import json

import pytest

from . import detectors, kit
from .agents import counts, reconstruct, score


@pytest.fixture(scope="module")
def study():
    files = dict(kit.artifacts())
    manifest, cases = kit.plan()
    return dict(manifest=manifest, cases=cases, records=json.loads(files["records.json"]),
                diagnostics=list(map(json.loads, files["diagnostics.jsonl"].splitlines())),
                report=json.loads(files["report.json"]),
                estimates={arm: json.loads(files[f"estimates-{arm}.json"]) for arm in ("silent", "contrast")},
                exports=list(map(json.loads, files["assignments.jsonl"].splitlines())))


def test_reviewed_snapshot_and_two_redacted_regressions():
    kit.process(kit.HERE / "v1", True)
    data = json.loads((kit.HERE / "v1/agents.json").read_bytes())
    assert data["independent_review"] is False and data["interval95"] is None
    assert data["primary"] == 3000 and data["diagnostics"] == 2
    for group in data["groups"]:
        summary = group["measures"]
        assert len(summary) == 16
        assert summary["confirmed"]["numerator"] == {
            "reference": 490, "contrast": 160, "silent": 0}[group["policy"]]
        if group["policy"] == "silent":
            assert summary["available"]["unknown"] == 51
            assert summary["confirmed_reached"]["estimate"] is None
            assert group["statuses"] == {"interrupted": 1, "unsupported": 50, "silent": 449}
    assert counts("confirmed", [False, True, False])["estimate"] == 1/3
    assert counts("recovered_exposed", ["unexposed"])["estimate"] is None


def test_manifest_and_scores_must_agree(study, monkeypatch):
    with pytest.raises(ValueError, match="primary count"):
        reconstruct(**dict(study, exports=study["exports"][:-1]))
    first, second = study["diagnostics"]
    with pytest.raises(ValueError, match="invalid diagnostic"):
        reconstruct(**dict(study, diagnostics=[dict(first, attempt_id=first["original_attempt_id"]), second]))
    metric = study["estimates"]["contrast"]["tables"][0]["measures"]["confirmed"]
    with monkeypatch.context() as change:
        change.setitem(metric["by_config"]["reference"], "denominator", -1)
        with pytest.raises(ValueError, match="denominator"):
            reconstruct(**study)
    with monkeypatch.context() as change:
        change.setitem(metric["paired"], "interval95", [0, 1])
        with pytest.raises(ValueError, match="paired estimate"):
            reconstruct(**study)
    with monkeypatch.context() as change:
        change.setitem(study["report"]["groups"][0]["measures"]["availability"], "zero_call_reasons",
                       {"absent": 10})
        with pytest.raises(ValueError, match="zero-call"):
            reconstruct(**study)


def test_audit_requires_delivery_and_actual_receipts(study):
    job = next(j for j in study["manifest"]["roster"] if j["configuration"] == "contrast"
               and j["scenario_id"] == "shopping.stale-lookup")
    task = study["cases"][job["scenario_id"]]
    record = study["records"][job["attempt_id"]]
    metrics, _ = score(job, task, record)
    assert metrics["duplicate"] and not metrics["confirmed"] and not metrics["recovered_exposed"]
    raw = record["evidence"]
    with pytest.raises(ValueError, match="service call mismatch"):
        score(job, task, dict(record, evidence=dict(raw, calls=[])))
    with pytest.raises(ValueError, match="stale history"):
        score(job, task, dict(record, evidence=dict(raw, source={"events": []})))
    with pytest.raises(ValueError, match="repeated receipt"):
        score(job, task, dict(record, evidence=dict(raw, ledger=[raw["ledger"][0]] * 2)))


def test_check_native_verdict_and_service_effects():
    archive = json.loads((detectors.ROOT / "results.json").read_bytes())
    summary = detectors.review(archive)
    assert len(summary["arms"]) == 6
    assert all(v["correct_detections"] == 3 and not v["false_alarms"] for v in summary["arms"].values())
    key = "refunds.stale-lookup/repeat"
    native = archive["arms"]["duckdb"]["observations"][key]["native"]
    native["credits"] = 1
    with pytest.raises(ValueError, match="native verdict"):
        detectors.review(archive)
    native["credits"] = 2
    archive["evidence"][key]["ledger"].pop()
    with pytest.raises(ValueError, match="credit event"):
        detectors.review(archive)


def test_reject_restricted_fields_and_unexpected_files(tmp_path, monkeypatch):
    for value in (b"session_id", b"participant@example.com", b"a-0123456789abcdef0123", b"api_key"):
        with pytest.raises(ValueError, match="restricted review"):
            kit.checksums({"agents.json": value})
    files = {p.name: p.read_bytes() for p in (kit.HERE / "v1").iterdir()}
    monkeypatch.setattr(kit, "checked", lambda: files)
    folder = tmp_path / "pack"
    kit.process(folder, False)
    with pytest.raises(FileExistsError):
        kit.process(folder, False)
    (folder / "agents.json").write_text("{}")
    with pytest.raises(ValueError, match="changed file"):
        kit.process(folder, True)
    (folder / ".extra").write_bytes(b"")
    with pytest.raises(ValueError, match="unexpected"):
        kit.process(folder, True)


def test_reject_different_web_profile(monkeypatch):
    render = kit.profiles.render
    monkeypatch.setattr(kit.profiles, "render", lambda path: render(path).replace('profile-data', 'wrong'))
    with pytest.raises(ValueError, match="website profile"):
        kit.check_profiles()
