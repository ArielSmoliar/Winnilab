from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys

import pytest

from labs.deployment import calibration, pilot
from labs.deployment.economics import HERE, VARIANTS, build, calibration_gaps
from labs.deployment.economics.__main__ import render
from labs.deployment.simulation import compare
from labs.deployment.economics.pricing import bill, break_even, unit_costs, validate


@pytest.fixture(scope="module")
def result():
    return build()


def test_worked_costs_and_zero_resolutions():
    prices = pilot.read(HERE / "prices.json")
    prices["cents"].update(general_hour=6000, qa_per_case=0, model_call=None)
    traces = [dict(mode="human-only", world=dict(condition="normal"),
                   minutes=dict(service=4), events=[]) for _ in range(100)]
    pools = dict(general=dict(staffed_hours=500 / 60, busy_minutes=400))
    costs = bill(traces, pools, prices, 80)
    assert costs["total"] == 500_000_000
    assert costs["per_assigned"] == 5_000_000
    assert costs["per_durable"] == 6_250_000
    assert costs["lines"]["general.idle"]["cost_usd_micros"] == 100_000_000
    assert unit_costs(500_000_000, 100, 0)["per_durable"] is None
    assert unit_costs(0, 0, 0)["per_assigned"] is None
    pools["general"]["busy_minutes"] += 1
    with pytest.raises(ValueError):
        bill(traces, pools, prices, 80)


def test_real_workload_requires_every_booked_pool():
    plan = pilot.read(pilot.HERE / "examples/support.json")
    config = pilot.read(pilot.HERE / "examples/operations.json")
    result = compare(plan, config)
    mode = result["modes"]["human-only"]
    traces = [r["trace"] for r in result["records"] if r["score"]["mode"] == "human-only"]
    prices = pilot.read(HERE / "prices.json")
    durable = mode["overall"]["durable"]["count"]
    skills = mode["skills"]
    assert skills["specialist"]["busy_minutes"] == 486
    assert bill(traces, skills, prices, durable)["total"] == 13_387_300_000
    for missing in skills:
        reduced = dict(skills)
        del reduced[missing]
        with pytest.raises(ValueError, match=f"missing {missing} pool"):
            bill(traces, reduced, prices, durable)


def test_rework_alone_requires_a_pool_and_cannot_be_offset_by_negative_minutes():
    prices = pilot.read(HERE / "prices.json")
    trace = dict(mode="ai-first", world=dict(condition="normal"), minutes=dict(rework=0), events=[])
    assert bill([trace], {}, prices, 0)["total"] is not None
    trace["minutes"]["rework"] = 1
    with pytest.raises(ValueError, match="missing general pool"):
        bill([trace], {}, prices, 0)
    trace["minutes"]["service"] = -1
    with pytest.raises(ValueError, match="nonnegative"):
        bill([trace], {}, prices, 0)


def test_unpriced_usage_and_price_validation():
    prices = pilot.read(HERE / "prices.json")
    prices["cents"]["model_call"] = None
    traces = [dict(mode="ai-first", world=dict(condition="normal"), minutes={},
                   events=[dict(kind="policy-lookup")])]
    cost = bill(traces, {}, prices, 1)
    assert cost["missing"] == ["model"]
    assert cost["known_subtotal"] > 0
    assert cost["total"] is cost["per_durable"] is cost["per_assigned"] is None
    for bad in (-1, True, 1.2):
        prices["cents"]["model_call"] = bad
        with pytest.raises(ValueError):
            validate(prices)
    with pytest.raises(ValueError):
        validate(dict(pilot.read(HERE / "prices.json"), as_of="2027-13-01"))


def test_bill_reconciles_paid_minutes_without_double_counting(result):
    for load in result["loads"].values():
        for name, candidates in load["candidates"].items():
            assert len(candidates) == 48
            for row in candidates:
                assert row["assigned"] == 100
                cost = row["cost_usd_micros"]
                lines = cost["lines"]
                assert cost["total"] == sum(line["cost_usd_micros"] for line in lines.values())
                assert row["paid_hours"] == (row["general"] + row["specialist"]) * 15 * (
                    6 if row["closes"] == "14:00" else 10)
                assert row["staff_minutes"] == sum(v["busy_minutes"] for v in row["skills"].values())
                for pool, stats in row["skills"].items():
                    assert sum(line["units"] for key, line in lines.items()
                               if key.startswith(pool + ".")) == stats["staffed_hours"] * 60
                assert lines["model"]["units"] == (0 if name == "human-only" else 100)
                assert lines["tools"]["units"] >= 100
                assert lines["quality_assurance"]["units"] == 100
                assert lines["setup"]["units"] == lines["operating"]["units"] == int(name != "human-only")
    assisted = result["loads"]["ordinary"]["least_hours_for_queue"]["ai-assisted"]
    lines = assisted["cost_usd_micros"]["lines"]
    for field in ("general.approval", "general.correction", "general.supervision",
                  "general.rework", "specialist.escalation"):
        assert lines[field]["cost_usd_micros"] > 0


def test_faster_mean_still_requires_specialists_and_does_not_pass(result):
    normal, peak = (result["loads"][name] for name in ("ordinary", "peak"))
    baseline = peak["least_hours_for_queue"]
    assert baseline["ai-first"]["average_handle_minutes"] < baseline["human-only"]["average_handle_minutes"]
    assert all(row["specialist"] == 3 for row in baseline.values())
    assert normal["least_hours_for_queue"]["ai-first"]["specialist"] == 1
    for group in peak["candidates"].values():
        assert all(not r["queue_coverage"] for r in group if r["specialist"] < 3)
        assert any(r["skills"]["specialist"]["peak_waiting"] > 1 for r in group)
    for load in (normal, peak):
        assert not any(load["any_within_limits"].values())
        for row in load["least_hours_for_queue"].values():
            assert row["queue_coverage"]
            assert "durable-resolution" in row["breaches"]["normal"]
    assert not result["rollout_authorized"] and not result["suitable_for_staffing_forecast"]
    assert "Modes with a feasible roster · none" in render(result)


def test_paired_variants_and_break_even(result):
    for name, load in result["loads"].items():
        sensitivity = load["sensitivity"]
        scenarios = sensitivity["variants"]
        assert set(scenarios) == set(VARIANTS)
        assert scenarios["base"]["modes"] == load["least_hours_for_queue"]
        for mode in pilot.MODES:
            rows = {key: v["modes"][mode] for key, v in scenarios.items()}
            assert len({(v["general"], v["specialist"], v["closes"]) for v in rows.values()}) == 1
            assert rows["volume-low"]["assigned"] == 80 and rows["volume-high"]["assigned"] == 120
            assert rows["handling-low"]["staff_minutes"] < rows["handling-high"]["staff_minutes"]
            if mode == "human-only":
                assert rows["price-high"] == rows["price-low"]
            else:
                assert rows["escalation-low"]["escalated"] < rows["escalation-high"]["escalated"]
                assert rows["price-low"]["cost_usd_micros"]["total"] < rows["price-high"]["cost_usd_micros"]["total"]
                assert rows["price-low"]["durable"] == rows["price-high"]["durable"]
        delta = scenarios["base"]["versus_human"]["ai-first"]
        assert delta["break_even"]["possible"] == (name == "peak")
        assert (delta["unit_cost_difference_usd_micros"] < 0) == (name == "peak")
        assert "volume-high" in sensitivity["scenario_ranges"]["ai-first"]["lost_queue_coverage"]
    comparison = deepcopy(result["loads"]["peak"]["least_hours_for_queue"])
    human, ai = comparison["human-only"], comparison["ai-first"]
    assert break_even(human, ai)["max_usd_micros_per_call"] == 57_793_300
    ai["durable"] = 0
    assert break_even(human, ai) is None


def test_holdout_failure_stays_visible_and_sensitive_details_are_excluded():
    setup, train, drift = [calibration.read(calibration.HERE / name)
                           for name in ("plan.json", "training.json", "drift.json")]
    report = calibration.check(setup, train, drift, calibration.freeze(setup, train))
    gaps = calibration_gaps(report, calibration.RULES)
    assert gaps["normal"] == "failed"
    assert gaps["specialist-exception"] == "illustrative-only"
    assert gaps["policy-conflict"] == "missing"


def test_cli_reproducible_and_invalid_prices_fail_closed(result, tmp_path):
    root = Path(__file__).resolve().parents[3]
    cmd = [sys.executable, "-S", "-m", "labs.deployment.economics"]
    env = dict(PYTHONPATH=str(root / "src"))
    assert json.loads(subprocess.check_output(cmd + ["--json"], cwd=root, env=env)) == result
    bad = tmp_path / "bad.json"
    bad.write_text('{"price":"private-token"}')
    run = subprocess.run(cmd + ["--prices", str(bad)], cwd=root, env=env, capture_output=True)
    assert run.returncode == 2 and not run.stdout and b"private-token" not in run.stderr
