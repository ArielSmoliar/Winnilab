"""Paired staffing and price scenarios on the frozen Harbor workload."""
from copy import deepcopy
from itertools import product
from pathlib import Path

from .. import calibration, pilot, simulation
from ..demo import decisions
from .pricing import bill, break_even, validate

HERE = Path(__file__).parent
HORIZON = 19 * 1440  # Five intake days plus two weeks to finish work and observe repeats.
GENERAL = (1, 2, 3, 4, 5, 6)
SPECIALIST = (1, 2, 3, 4)
CLOSING = ("14:00", "18:00")
LOADS = ("ordinary", "peak")
VARIANTS = ("base", "volume-low", "volume-high", "escalation-low", "escalation-high",
            "handling-low", "handling-high", "price-low", "price-high")


def calibration_gaps(report, rules):
    """Only emit names from the predeclared rules. No historical rows enter the sweep."""
    if report["format"] != calibration.VERSION or type(report["synthetic"]) is not bool:
        raise ValueError("expected an M27 calibration report")
    gaps = {}
    for segment in rules:
        result = report["segments"].get(segment)
        if not result:
            gaps[segment] = "missing"
        elif result["calibrated"] is not True or result["failed_checks"]:
            gaps[segment] = "failed"
        elif report["synthetic"] or result["suitable_for_staffing_forecast"] is not True:
            gaps[segment] = "illustrative-only"
    return gaps


def vary(plan, config, prices, variant):
    """Keep the common cases and draws fixed, change one declared input at a time."""
    plan, config, prices = deepcopy((plan, config, prices))
    if variant not in VARIANTS:
        raise ValueError("unknown sensitivity")
    if variant.startswith("volume"):
        # Each of the five days has an identical mix of twenty conditions.
        # Add/remove four arrivals per day with one day's mix over the week.
        tickets = plan["workload"]["primary"]
        selected = {20 * (i // 4) + i for i in range(20)}
        if variant == "volume-low":
            tickets[:] = [row for i, row in enumerate(tickets) if i not in selected]
        else:
            extra = [dict(tickets[i], case_id=f"extra-{n:03d}")
                     for n, i in enumerate(sorted(selected), 101)]
            tickets.extend(extra)
            tickets.sort(key=lambda row: row["at"])
    elif variant.startswith("escalation"):
        config["confidence_threshold"] = 60 if variant == "escalation-low" else 95
    elif variant.startswith("handling"):
        multiplier = 80 if variant == "handling-low" else 120
        config["handling_minutes"] = {
            kind: [max(1, (v * multiplier + 50) // 100) for v in values]
            for kind, values in config["handling_minutes"].items()}
    elif variant.startswith("price"):
        price = prices["cents"]["model_call"]
        if price is not None:
            prices["cents"]["model_call"] = 0 if variant == "price-low" else 2 * price
    return plan, config, prices


def run(plan, config, prices, load, staffing):
    general, specialist, closes = staffing
    deployment = plan["deployment"]
    service = dict(deployment["service_utc"], closes=closes)
    plan = dict(plan, deployment=dict(deployment, service_utc=service))
    config = dict(config, workers=dict(general=general, specialist=specialist))
    result = simulation.compare(plan, config, load, horizon=HORIZON)
    checks = decisions(plan, result)["assessment"]["review"]
    outputs = {}
    for mode, arm in result["modes"].items():
        totals = arm["overall"]
        n = totals["assigned"]
        counts = totals["counts"]
        traces = [row["trace"] for row in result["records"] if row["score"]["mode"] == mode]
        failures = {r["condition"]: r["breaches"] for r in checks
                    if r["mode"] == mode and r["decision"] != "within-limits"}
        served = [t["job"] for t in traces if t["job"]["status"] == "done"]
        handling = sum(job["end"] - job["start"] for job in served)
        lost_followups = sum(t["follow_job"]["status"] != "done" for t in traces if t["follow_job"])
        queue_ok = not (counts["pending"] or counts["abandoned"] or
                        any(set(b) & {"queue_depth", "wait_minutes"} for b in failures.values()))
        outputs[mode] = dict(
            general=general, specialist=specialist, closes=closes, skills=arm["skills"],
            assigned=n, durable=counts["durable"], escalated=counts["escalation"],
            repeat=counts["repeat"], abandoned=counts["abandoned"], late_replies=counts["reply_breach"],
            staff_minutes=totals["staff_minutes"], minutes_per_assignment=totals["staff_minutes"] / n,
            served=len(served), average_handle_minutes=handling / len(served) if served else None,
            unserved_followups=lost_followups, paid_hours=sum(v["staffed_hours"] for v in arm["skills"].values()),
            queue_coverage=queue_ok, within_pilot_limits=queue_ok and not failures and not lost_followups,
            breaches=failures, cost_usd_micros=bill(traces, arm["skills"], prices, counts["durable"]))
    return outputs


def contrast(human, other):
    reference = human["cost_usd_micros"]["per_durable"]
    candidate = other["cost_usd_micros"]["per_durable"]
    return dict(durable_difference=other["durable"] - human["durable"],
                staff_minutes_difference=other["staff_minutes"] - human["staff_minutes"],
                unit_cost_difference_usd_micros=(candidate - reference
                                                if None not in (candidate, reference) else None),
                break_even=break_even(human, other))


def sweep(plan, config, prices, load):
    candidates = {mode: [] for mode in pilot.MODES}
    for staffing in product(GENERAL, SPECIALIST, CLOSING):
        for mode, row in run(plan, config, prices, load, staffing).items():
            candidates[mode].append(row)
    coverage = {}
    for mode, rows in candidates.items():
        options = [row for row in rows if row["queue_coverage"]]
        # Choose by paid hours only. Do not treat missing prices as free work.
        if options:
            coverage[mode] = min(options, key=lambda r: r["paid_hours"])
    return dict(candidates=candidates, least_hours_for_queue=coverage,
                any_within_limits={mode: any(r["within_pilot_limits"] for r in rows)
                                   for mode, rows in candidates.items()})


def sensitivity(plan, config, prices, load, coverage):
    """Freeze the roster for each mode before perturbing a single variable."""
    if set(coverage) != set(pilot.MODES):
        return None
    rosters = {mode: (r["general"], r["specialist"], r["closes"]) for mode, r in coverage.items()}
    variants = {}
    for variant in VARIANTS:
        p, c, rates = vary(plan, config, prices, variant)
        runs = {key: run(p, c, rates, load, key) for key in sorted(set(rosters.values()))}
        rows = {mode: runs[key][mode] for mode, key in rosters.items()}
        variants[variant] = dict(
            model_call_cents=rates["cents"]["model_call"], threshold=c["confidence_threshold"],
            modes=rows, versus_human={m: contrast(rows["human-only"], rows[m]) for m in pilot.MODES[1:]})
    bounds = {}
    for mode in pilot.MODES[1:]:
        values = [v["versus_human"][mode]["unit_cost_difference_usd_micros"] for v in variants.values()]
        differences = [v["versus_human"][mode]["durable_difference"] for v in variants.values()]
        bounds[mode] = dict(
            durable_difference=[min(differences), max(differences)],
            unit_cost_difference_usd_micros=[min(values), max(values)] if None not in values else None,
            lost_queue_coverage=[k for k, v in variants.items() if not v["modes"][mode]["queue_coverage"]])
    return dict(variants=variants, scenario_ranges=bounds)


def build(prices=None, baseline=None):
    plan = pilot.read(pilot.HERE / "examples/support.json")
    config = pilot.read(pilot.HERE / "examples/operations.json")
    if prices is None:
        prices = pilot.read(HERE / "prices.json")
    validate(prices)
    if baseline is None:
        setup, train, hold = [calibration.read(calibration.HERE / name)
                              for name in ("plan.json", "training.json", "holdout.json")]
        baseline = calibration.check(setup, train, hold, calibration.freeze(setup, train))

    loads = {}
    for load in LOADS:
        summary = sweep(plan, config, prices, load)
        summary["sensitivity"] = sensitivity(plan, config, prices, load, summary["least_hours_for_queue"])
        loads[load] = summary
    return dict(format="winnilab-support-economics/1", observation="simulated",
                suitable_for_staffing_forecast=False, rollout_authorized=False,
                calibration_gaps=calibration_gaps(baseline, plan["support"]["rules"]),
                deployment=plan["deployment"]["arrivals_utc"], horizon_minutes=HORIZON,
                plan_sha256=pilot.digest(plan), operations_sha256=pilot.digest(config),
                prices=prices, loads=loads)
