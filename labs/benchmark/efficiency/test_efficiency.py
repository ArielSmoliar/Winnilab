import json
from pathlib import Path

import pytest

from labs.benchmark.efficiency.report import report
from labs.benchmark.efficiency.pilot import journal
from labs.benchmark.pilot import batch


@pytest.fixture
def data():
    example = json.loads(Path(__file__).with_name("example.json").read_bytes())
    return example["assignments"], example["attempts"]


def test_failed_spend_and_diagnostics(data):
    roster, attempts = data
    result = report(roster, attempts)
    primary = result["primary"]
    assert primary == report(roster, attempts[:-1])["primary"]
    assert primary["measures"]["cost_usd_micros"]["total"] == 2000000
    assert primary["per_assignment_usd_micros"] == 500000
    assert primary["per_confirmed_usd_micros"] == 1000000
    assert result["all_spend_usd_micros"] == 2250000
    assert result["diagnostics"]["cost_usd_micros"]["total"] == 250000
    assert primary["measures"]["wall_us"]["p50"] == 250000
    assert primary["measures"]["wall_us"]["p95"] == 500000
    assert result["by"]["configuration"]["fake-1"] == primary
    assert result["by"]["condition"]["normal"]["assigned"] == 2
    assert result["by"]["family"]["refunds"]["per_confirmed_usd_micros"] is None


def test_unknown_price_and_missing_attempt_are_not_free(data):
    roster, attempts = data
    attempts[0].update(basis="unknown", pricing_revision=None, tokens=None, cost_usd_micros=None)
    result = report(roster, attempts)
    assert result["primary"]["per_assignment_usd_micros"] is None
    assert result["primary"]["per_confirmed_usd_micros"] is None
    assert result["primary"]["measures"]["tokens"]["missing"] == 1
    assert result["all_spend_usd_micros"] is None
    assert result["primary"]["cost_coverage"] == {"known": 3, "of": 4}
    assert report(roster, attempts[1:])["primary"]["assigned"] == 4


@pytest.mark.parametrize("key,value", [("cost_usd_micros", -1), ("currency", "other"),
                                       ("pricing_revision", None), ("tokens", True),
                                       ("assignment_id", "not-planned"), ("attempt_id", "p2")])
def test_invalid_usage_rejected(data, key, value):
    roster, attempts = data
    attempts[0][key] = value
    with pytest.raises(ValueError):
        report(roster, attempts)


def test_retry_cannot_replace_or_duplicate(data):
    roster, attempts = data
    with pytest.raises(ValueError):
        report(roster, attempts + [dict(attempts[-1], attempt_id="another")])
    roster[-1]["retry_eligible"] = False
    with pytest.raises(ValueError):
        report(roster, attempts)


def test_free_scripted_pilot_keeps_normalized_replay_stable(tmp_path):
    folder = tmp_path / "pilot"
    batch.create(folder, "361", "spontaneous")
    batch.run(folder)
    primary = journal(folder)["primary"]
    assert primary["assigned"] == 60 and primary["confirmed"] == 34
    assert primary["per_confirmed_usd_micros"] == 0
    assert primary["measures"]["wall_us"]["observed"] == 60
    assert primary["measures"]["simulated_ms"]["total"] > 0
    assert primary["measures"]["service_calls"]["total"] > 60
    assert primary["measures"]["tokens"]["total"] == 0
    assert b"wall_us" not in (folder / "rows.jsonl").read_bytes()
    elapsed = list(folder.glob("*.elapsed"))
    elapsed[0].write_bytes(elapsed[1].read_bytes())
    with pytest.raises(ValueError):
        journal(folder)


def test_interrupted_run_and_retry(tmp_path):
    folder = tmp_path / "pilot"
    manifest = batch.create(folder, "budget", "required")

    def timeout(*args):
        raise batch.NoResponseBeforeDispatch

    batch.run(folder, runner=timeout)
    batch.record_retry(folder, manifest["assignments"][0], "retry", 25)
    result = journal(folder)
    assert result["diagnostics"]["cost_usd_micros"]["total"] == 250000
    assert result["primary"]["measures"]["wall_us"]["observed"] == 1
    assert result["primary"]["assigned"] == 60
    assert result["all_spend_usd_micros"] is None


def test_fake_provider_charges_are_retained_on_failure(data):
    # Four authorized dispatches. A failed task consumed its primary budget too.
    roster, calls = data
    primary = batch.Limits(max_calls=4, max_cents=200)
    reserve = batch.Limits(max_calls=1, max_cents=25)
    for record in calls:
        limit = reserve if record["original_attempt_id"] else primary
        limit.reserve(record["cost_usd_micros"] // 10000)
    with pytest.raises(ValueError, match="exhausted"):
        primary.reserve(1)
    actual = report(roster, calls)
    assert actual["all_spend_usd_micros"] == (primary.reserved + reserve.reserved) * 10000
    assert actual["primary"]["measures"]["cost_usd_micros"]["total"] == primary.reserved * 10000


def test_missing_primary_cannot_be_relabelled_as_retry(data):
    roster, attempts = data
    attempts[-1]["attempt_id"] = attempts[0]["attempt_id"]
    with pytest.raises(ValueError, match="ineligible"):
        report(roster, attempts[1:])
