"""Public projections of Harbor's matched simulation. No raw records or external input."""
from collections import defaultdict
from pathlib import Path

from winnilab.bundle import canonical

from .. import calibration, economics, pilot, simulation
from ..demo import decisions
from ..economics.pricing import bill
from . import forks

HERE = Path(__file__).parent
LOADS = ("ordinary", "peak", "outage")
# Keep the same assignment denominator. Vary one operating assumption at a time.
SETTINGS = ("base", "handling-low", "handling-high", "escalation-low",
            "escalation-high", "price-low", "price-high")


def allocate(traces, skills, prices):
    """Reconcile every microdollar to the shared roster once, including idle shifts."""
    by_type = defaultdict(list)
    for t in traces:
        by_type[t["world"]["condition"]].append(t)
    usage = {}
    for key, group in by_type.items():
        # Reuse the itemized bill for minutes, calls and reviews. Split only the
        # fixed lines and idle time below. No type pays another type's labor.
        busy = sum(sum(t["minutes"].values()) for t in group)
        pool = {calibration.skill(key): dict(busy_minutes=busy, staffed_hours=busy / 60)}
        usage[key] = bill(group, pool, prices, 0)["lines"]

    full = bill(traces, skills, prices, 0)
    totals = dict.fromkeys(by_type, 0)
    for name, line in full["lines"].items():
        if not line["units"]:
            continue
        if name in ("setup", "operating"):
            weights = {k: len(group) for k, group in by_type.items()}
        elif name.endswith(".idle"):
            weights = {k: len(group) for k, group in by_type.items()
                       if calibration.skill(k) == name.split(".")[0]}
        else:
            weights = {k: lines[name]["units"] for k, lines in usage.items() if name in lines}
            if sum(weights.values()) != line["units"]:
                raise ValueError("cost quantities differ")
        # Cumulative rounding conserves totals even for sub-cent line items.
        total = line["cost_usd_micros"]
        n, previous = sum(weights.values()), 0
        used = 0
        for key, weight in sorted(weights.items()):
            if not weight:
                continue
            if total is None:
                totals[key] = None
            else:
                used += weight
                current = total * used // n
                if totals[key] is not None:
                    totals[key] += current - previous
                previous = current
    if full["total"] is not None and sum(totals.values()) != full["total"]:
        raise ValueError("cost allocation differs")
    return dict(totals, all=full["total"])


def recommend(review, metrics, gap):
    """Apply service and evidence gates before considering any permitted scope."""
    blockers = list(review["breaches"])
    if metrics["critical"] and "critical_errors" not in blockers:
        blockers.append("critical_errors")
    if metrics["false_closures"]:
        blockers.append("false-closure")
    if review["follow_up_pending"] or metrics["incomplete"]:
        blockers.append("follow-up")
    if metrics["unknown"]:
        blockers.append("missing-ledger")
    if gap:
        blockers.append("calibration-" + gap)
    if metrics["per_durable_micros"] is None:
        blockers.append("no-unit-cost")
    if review["decision"] == "stop" or metrics["critical"] or metrics["false_closures"]:
        action = "stop"
    elif review["scope"] == "human-only":
        action = "retain"
    elif blockers or review["decision"] != "within-limits":
        action = "gather-evidence"
    else:
        action = {"human-approval": "assist", "act-with-handoff": "bounded-test"}[review["scope"]]
    return dict(action=action, reasons=blockers, scope=review["scope"],
                owner=review["rollback_owner"])


def _metrics(table, records, cost):
    n, counts = table["assigned"], table["counts"]
    wait = table["timing_minutes"]["wait"]
    return dict(
        assigned=n, durable=counts["durable"], verified=n - counts["missed"],
        repeat=counts["repeat"], critical=counts["critical"], false_closures=counts["false_closure"],
        unknown=counts["unknown"], incomplete=table["incomplete"],
        assisted=sum(r["score"]["staff_minutes"] > 0 for r in records),
        staff_minutes=table["staff_minutes"], escalated=counts["escalation"],
        staff_touches=sum(int(t["job"]["status"] == "done" and t["job"]["worker"] != "scripted")
                          + int(bool(t["follow_job"]) and t["follow_job"]["status"] == "done")
                          for t in (r["trace"] for r in records)),
        replies_late=counts["reply_breach"], wait_count=wait["observed"],
        p95_wait=wait["p95"], max_wait=wait["maximum"], survey=table["satisfaction"]["responses"],
        satisfaction=table["satisfaction"]["value"], total_micros=cost,
        per_durable_micros=round(cost / counts["durable"]) if cost is not None and counts["durable"] else None)


def _run(plan, config, prices, load, gaps):
    data = simulation.compare(plan, config, load, horizon=economics.HORIZON)
    evaluation = decisions(plan, data)
    reviews = {(r["condition"], r["mode"]): r for r in evaluation["assessment"]["review"]}
    groups = {k: {} for k in [*plan["support"]["rules"], "all"]}
    for mode in pilot.MODES:
        arm = data["modes"][mode]
        records = [r for r in data["records"] if r["score"]["mode"] == mode]
        costs = allocate([r["trace"] for r in records], arm["skills"], prices)
        for key, table in arm["by_condition"].items():
            subset = [r for r in records if r["score"]["condition"] == key]
            metrics = _metrics(table, subset, costs[key])
            metrics["queue_depth"] = evaluation["inputs"]["primary"][key][mode]["queue_depth"]
            metrics["recommendation"] = recommend(reviews[key, mode], metrics, gaps.get(key))
            groups[key][mode] = metrics
        groups["all"][mode] = _metrics(arm["overall"], records, costs["all"])
    return groups


def build():
    """Use only published synthetic inputs. Keep the identical 100 tickets in all stress runs."""
    plan = pilot.read(pilot.HERE / "examples/support.json")
    config = pilot.read(pilot.HERE / "examples/operations.json")
    prices = pilot.read(economics.HERE / "prices.json")
    setup, train, hold = [calibration.read(calibration.HERE / name)
                          for name in ("plan.json", "training.json", "holdout.json")]
    baseline = calibration.check(setup, train, hold, calibration.freeze(setup, train))
    rules = plan["support"]["rules"]
    gaps = economics.calibration_gaps(baseline, rules)
    loads = {}
    for load in LOADS:
        alternatives = {name: _run(*economics.vary(plan, config, prices, name), load, gaps)
                        for name in SETTINGS}
        groups = alternatives["base"]
        for key, modes in groups.items():
            for mode, row in modes.items():
                bounds = {}
                for field in ("durable", "per_durable_micros", "p95_wait"):
                    values = [g[key][mode][field] for g in alternatives.values()]
                    bounds[field] = [min(values), max(values)] if None not in values else None
                row["range"] = bounds
        loads[load] = groups
    return dict(format="winnilab-support-report/1", observation="simulated", rollout_authorized=False,
                horizon_days=economics.HORIZON // 1440, follow_up_days=plan["deployment"]["follow_up_days"],
                staffing=config["workers"], prices_as_of=prices["as_of"], settings=list(SETTINGS),
                limits={k: dict(v["limits"], resolution_minutes=v["resolution_minutes"],
                                reply_minutes=v["reply_minutes"]) for k, v in rules.items()},
                calibration=gaps, loads=loads, examples={k: forks.export(k) for k in forks.EXAMPLES})


def files():
    """Use one canonical JSON payload for the standalone page and the download."""
    payload = canonical(build()).decode().replace("<", r"\u003c") + "\n"
    html = (HERE / "report.html").read_text(encoding="utf-8")
    html = html.replace("{{styles}}", (HERE / "report.css").read_text(encoding="utf-8"))
    html = html.replace("{{script}}", (HERE / "report.js").read_text(encoding="utf-8"))
    return {"support-report.html": html.replace("{{data}}", payload), "support-report.json": payload}
