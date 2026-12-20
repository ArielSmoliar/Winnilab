import json
import os
import subprocess
import sys

import pytest

from labs.deployment.calibration import HERE, check, freeze, read


@pytest.fixture
def sample():
    return tuple(read(HERE/name) for name in ("plan.json", "training.json", "holdout.json"))


def run(*args):
    return subprocess.run([sys.executable, "-S", "-m", "labs.deployment.calibration", *args],
                          cwd=HERE.parents[2], env=dict(os.environ, PYTHONPATH="src"),
                          text=True, capture_output=True)


def test_frozen_profile_and_queue_replay(sample):
    plan, training, held = sample
    token = freeze(plan, training)
    report = check(*sample, token)
    regular = report["segments"]["normal"]
    assert regular["fit"] == dict(arrivals_by_hour={"08": 10}, service_minutes_p50=10,
                                  service_minutes_p95=12, mean_touches=1.1, reopen_rate=.1,
                                  escalation_rate=0)
    assert regular["predicted"] == dict(staff_minutes=110, wait_p50=0, wait_p95=7,
                                        throughput=10, durable_percent=90)
    assert regular["observed"] == dict(regular["predicted"], staff_minutes=115, wait_p95=8)
    assert regular["calibrated"] and not regular["suitable_for_staffing_forecast"]
    assert report["segments"]["specialist-exception"]["fit"]["escalation_rate"] == 1
    assert report["all_calibrated"]
    assert run().stdout == json.dumps(report, sort_keys=True, indent=2) + "\n"
    # Training waits are not copied into the forecast. Capacity changes the simulated waits.
    plan["workers"]["general"] = 2
    updated = check(*sample, freeze(plan, training))["segments"]["normal"]
    assert updated["predicted"]["wait_p95"] == 0
    assert "staffing-mismatch" in updated["failed_checks"]


def test_privacy_preserving_cli_and_failed_holdout(sample):
    token = run("freeze", HERE/"plan.json", HERE/"training.json")
    assert token.returncode == 0 and token.stdout.strip() == freeze(*sample[:2])
    drift = run("check", HERE/"plan.json", HERE/"training.json", token.stdout.strip(),
                HERE/"drift.json")
    assert drift.returncode == 1 and not drift.stderr
    result = json.loads(drift.stdout)["segments"]
    original = check(*sample, token.stdout.strip())["segments"]
    for name, row in result.items():
        assert row["predicted"] == original[name]["predicted"]
        assert row["fit"] == original[name]["fit"]
    assert result["normal"]["failed_checks"] == ["wait_p95", "staff_minutes"]
    assert not result["normal"]["suitable_for_staffing_forecast"]
    assert result["specialist-exception"]["calibrated"]


def test_keep_unserved_and_repeat_contacts_in_denominator(sample):
    plan, train, held = sample
    for history in (train, held):
        history["cases"][0].update(touches=0, staff_minutes=0, wait_minutes=30,
                                   resolution_minutes=None)
        history["cases"][3]["repeat"] = True
    report = check(*sample, freeze(plan, train))
    result = report["segments"]["normal"]
    assert not report["rollout_authorized"]
    for mode in ("predicted", "observed"):
        assert result[mode]["throughput"] == 9
        assert result[mode]["durable_percent"] == 70
        assert result[mode]["wait_p95"] == 30


def test_frozen_inputs(sample):
    plan, train, held = sample
    commitment = freeze(plan, train)
    train["cases"].reverse()
    assert freeze(plan, train) == commitment
    plan["tolerances"]["wait_p95"] += 2
    with pytest.raises(ValueError, match="Frozen"):
        check(*sample, commitment)
    plan["tolerances"]["wait_p95"] -= 2
    train["cases"][0]["escalated"] = False
    with pytest.raises(ValueError, match="Frozen"):
        check(*sample, commitment)


def test_sparse_segments_and_missing_followup(sample):
    plan, training, held = sample
    held["cases"] = [r for r in held["cases"] if r["segment"] == "normal"]
    held["cases"][0]["follow_up"] = "missing"
    result = check(*sample, freeze(plan, training))["segments"]
    assert result["normal"]["holdout_missing_follow_up"] == 1
    assert result["normal"]["observed"]["durable_percent"] == 80
    assert "incomplete-follow-up" in result["normal"]["failed_checks"]
    sparse = result["specialist-exception"]
    assert sparse["observed"]["wait_p95"] is None and sparse["observed"]["durable_percent"] is None
    assert sparse["holdout_n"] == 0 and "insufficient-sample" in sparse["failed_checks"]
    assert not any(row["calibrated"] for row in result.values())


def test_changed_quality_and_insufficient_coverage(sample):
    plan, training, held = sample
    plan["source"] = "sanitized-helpdesk"
    plan["gaps"] = ["partial-export"]
    for row in held["cases"]:
        row.update(resolution_minutes=None, reopened=False)
    result = check(*sample, freeze(plan, training))
    for group in result["segments"].values():
        assert group["failed_checks"] == ["declared-data-gap", "throughput", "durable_percent"]
        assert not group["suitable_for_staffing_forecast"]


@pytest.mark.parametrize("field", ["source", "gaps", "authorized_use", "retention_days"])
def test_required_terms(sample, field):
    plan, train, _ = sample
    del plan[field]
    with pytest.raises(ValueError):
        freeze(plan, train)


@pytest.mark.parametrize("bad", [
    {"arrival": "2027-01-04T08:00+02:00"}, {"arrival": "2027-01-18T08:00-05:00"},
    {"arrival": "2027-99-99T08:00+02:00"}, {"workers": False}, {"touches": 0},
    {"case_id": "c-000001"}, {"case_id": "c-000017"}, {"follow_up": "unknown"}
])
def test_window_and_shape_checks(sample, bad):
    plan, train, held = sample
    held["cases"][0].update(bad)
    with pytest.raises(ValueError):
        check(*sample, freeze(plan, train))


def test_follow_up_embargo(sample):
    plan, train, _ = sample
    plan["holdout_start"] = "2027-01-11"
    with pytest.raises(ValueError, match="seven full days"):
        freeze(plan, train)


def test_no_input_strings_in_cli_or_export(sample, tmp_path):
    plan, train, held = sample
    token = freeze(plan, train)
    export = json.dumps(check(*sample, token))
    assert all(value not in export for value in
               ["c-000016", "2027-01-18", "+02:00", token, "case_id", "authorized_use"])
    for key, secret in (("case_id", "private@example.invalid"), ("segment", "Bearer seeded-token"),
                        ("notes", "Private customer message"), ("private-key", "sk-private-123")):
        row = held["cases"][0]
        path = tmp_path/secret
        path.write_text(json.dumps(dict(cases=[dict(row, **{key: secret})])))
        rejected = run("check", HERE/"plan.json", HERE/"training.json", token, path)
        assert rejected.returncode == 2 and not rejected.stdout and rejected.stderr
        assert secret not in rejected.stderr and key not in rejected.stderr
        assert "Traceback" not in rejected.stderr


def test_bad_files_do_not_echo_path_or_key(tmp_path):
    secret = tmp_path/"private-key"
    for content in (b'{"private-key":0,"private-key":1}', b'{"private-key":', b"\xff", b" " * (2**20+1)):
        secret.write_bytes(content)
        with pytest.raises(ValueError) as error:
            read(secret)
        assert "private-key" not in str(error.value)
