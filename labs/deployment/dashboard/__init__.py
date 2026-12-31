"""Offline Harbor staffing decision. Only bundled fictional inputs may enter this report."""
from math import ceil, sqrt
from pathlib import Path

from winnilab.bundle import canonical

from .. import calibration, economics, pilot, report, simulation


def interval(count, n):
    """Two-sided 95% Wilson score interval, basis points."""
    if not n:
        return None
    z = 1.95996398454
    p = count / n
    half = z * sqrt(n * p * (1 - p) + z * z / 4)
    return [round(10000 * (count + z * z / 2 + sign * half) / (n + z * z))
            for sign in (-1, 1)]


def roi(reference, total, investment, baseline_durable, durable):
    """19-day modeled return in basis points, only when durable volume is positive and matched."""
    if (reference is None or total is None or not investment or investment < 0
            or not durable or baseline_durable != durable):
        return None
    return round(10000 * (reference - total) / investment)


def decision(row, specialist_hours):
    """Respect the support report's decision. Unserved repeat work can only tighten it."""
    action = row["recommendation"]["action"]
    reasons = list(row["recommendation"]["reasons"])
    if not specialist_hours or specialist_hours < 0:
        reasons.append("missing-specialist")
    if row["critical"] or row["false_closures"] or "missing-specialist" in reasons:
        action = "stop"
    if row["unserved_followups"]:
        reasons.append("unserved-follow-up")
    if reasons or row["incomplete"] or row["unknown"] or row["per_durable_micros"] is None:
        if action not in ("stop", "retain"):
            action = "gather-evidence"
    return action, reasons


def _holdout():
    setup, train, hold = [calibration.read(calibration.HERE / name)
                          for name in ("plan.json", "training.json", "holdout.json")]
    check = calibration.check(setup, train, hold, calibration.freeze(setup, train))
    if not check["synthetic"]:
        raise ValueError("expected the fictional calibration control")
    result = {}
    for key, row in check["segments"].items():
        n = row["holdout_n"]
        rate = row["observed"]["durable_percent"]
        known = not row["holdout_missing_follow_up"] and rate is not None
        count = round(n * rate / 100) if known else None
        result[key] = dict(n=n, durable=count, calibrated=row["calibrated"],
                           interval_basis_points=interval(count, n) if known else None)
    return result


def _cost(arm, traces, prices, human, group):
    bill = economics.bill(traces, arm["skills"], prices, group["durable"])
    if bill["total"] != group["total_micros"]:
        raise ValueError("support report differs from the staffing bill")
    items = {}
    for name, line in bill["lines"].items():
        labor = name.split(".")[-1]
        if "." not in name:
            key = name
        elif labor in ("approval", "supervision"):
            key = "review"
        elif labor in ("correction", "rework"):
            key = "rework"
        else:
            key = "roster"
        value = line["cost_usd_micros"]
        old = items.get(key, 0)
        items[key] = old + value if None not in (value, old) else None
    ai_charges = [items[k] for k in ("model", "setup", "operating")]
    investment = sum(ai_charges) if None not in ai_charges else None
    skills = {k: dict(busy_minutes=v["busy_minutes"], staffed_hours=int(v["staffed_hours"]))
              for k, v in arm["skills"].items()}
    return dict(items=items, skills=skills, investment_micros=investment,
                total_micros=bill["total"], missing=bill["missing"],
                released_minutes=human["staff_minutes"] - group["staff_minutes"],
                roi_basis_points=roi(human["total_micros"], bill["total"], investment,
                                     human["durable"], group["durable"]))


def _load(plan, config, prices, load, groups):
    replay = simulation.compare(plan, config, load, horizon=economics.HORIZON)
    costs = {}
    for mode, arm in replay["modes"].items():
        traces = [r["trace"] for r in replay["records"] if r["score"]["mode"] == mode]
        costs[mode] = _cost(arm, traces, prices, groups["all"]["human-only"], groups["all"][mode])
        for key, modes in groups.items():
            row = modes[mode]
            table = arm["overall"] if key == "all" else arm["by_condition"][key]
            row.update(reopened=table["counts"]["reopened"],
                       resolution_breaches=table["counts"]["resolution_breach"],
                       complete=row["assigned"] - row["incomplete"],
                       unserved_followups=sum(1 for t in traces if t["follow_job"]
                                              and t["follow_job"]["status"] != "done"
                                              and (key == "all" or t["world"]["condition"] == key)))
            if key != "all":
                rules = plan["support"]["rules"][key]["limits"]
                row["required"] = ceil(row["assigned"] * rules["min_durable_percent"] / 100)
                hours = arm["skills"].get("specialist", {}).get("staffed_hours", 0)
                row["decision"], row["blockers"] = decision(row, hours)
    return dict(groups=groups, costs=costs)


def _rush(plan, config, prices):
    # Freeze the published minimum-hour rosters for initial rush coverage (#73).
    result = {}
    for mode, general in zip(pilot.MODES, (5, 4, 3), strict=True):
        row = economics.run(plan, config, prices, "peak", (general, 3, "14:00"))[mode]
        result[mode] = {k: row[k] for k in ("general", "specialist", "paid_hours", "durable",
                                            "unserved_followups", "within_pilot_limits", "breaches")}
        result[mode]["paid_hours"] = int(row["paid_hours"])
        unit = row["cost_usd_micros"]["per_durable"]
        result[mode]["per_durable_micros"] = round(unit) if unit is not None else None
    return result


def _sensitivity(plan, config, prices):
    """One factor per run on the same base roster. Overtime is a cost stress only."""
    result = {}
    for name in economics.VARIANTS:
        p, c, rates = economics.vary(plan, config, prices, name)
        row = economics.run(p, c, rates, "peak", (1, 1, "18:00"))["ai-first"]
        unit = row["cost_usd_micros"]["per_durable"]
        result[name] = dict(assigned=row["assigned"], durable=row["durable"],
                            escalated=row["escalated"], staff_minutes=row["staff_minutes"],
                            per_durable_micros=round(unit) if unit is not None else None)
    return result


def build():
    plan = pilot.read(pilot.HERE / "examples/support.json")
    config = pilot.read(pilot.HERE / "examples/operations.json")
    prices = pilot.read(economics.HERE / "prices.json")
    summary = report.build()
    loads = {k: _load(plan, config, prices, k, g) for k, g in summary["loads"].items()}
    # Additional paid reconciliation per timeout, beyond the staff time in the simulator.
    peak = loads["peak"]["groups"]
    extra = 5 * peak["refund-timeout"]["ai-first"]["assigned"]
    rate = prices["cents"]["general_hour"]
    delay = dict(extra_minutes=extra,
                 extra_micros=round(extra * rate * 10000 / 60) if rate is not None else None)
    fork = summary["examples"]["missed-handoff"]
    example = dict(credit_visible_minute=fork["credit_visible_minute"])
    for name, branch in fork["branches"].items():
        example[name] = dict(durable=branch["durable"], missed_handoff=branch["missed_handoff"],
                             credits=sum(e["action"] == "issue-refund" for e in branch["ledger"]),
                             confirmations=sum(e["action"] == "confirm-credit" for e in branch["ledger"]))
    return dict(format="winnilab-support-dashboard/1", observation="simulated",
                rollout_authorized=False, observed_partner_results=None, cash_savings=None,
                interval_method="Wilson 95% on fictional holdout",
                staffing=config["workers"], sensitivity_load="peak", sensitivity_mode="ai-first",
                price_units="USD microdollars",
                plan_sha256=pilot.digest(plan), operations_sha256=pilot.digest(config),
                prices_sha256=pilot.digest(prices), prices_as_of=prices["as_of"],
                horizon_days=summary["horizon_days"], follow_up_days=summary["follow_up_days"],
                limits=summary["limits"], holdout=_holdout(), loads=loads,
                sensitivity=_sensitivity(plan, config, prices), delayed_confirmation=delay,
                rush=_rush(plan, config, prices), example=example)


def files():
    from .render import render

    data = build()
    payload = canonical(data) + b"\n"
    return {"dashboard.json": payload,
            "dashboard.html": render(data, payload).encode("utf-8")}


def export(folder):
    folder = Path(folder)
    outputs = files()
    folder.mkdir(mode=0o700)
    for name, content in outputs.items():
        with (folder / name).open("xb") as stream:
            stream.write(content)


def verify(folder):
    root = Path(folder)
    outputs = files()
    if root.is_symlink() or {p.name for p in root.iterdir()} != set(outputs):
        raise ValueError("expected exactly two public dashboard files")
    for name, content in outputs.items():
        path = root / name
        if path.is_symlink() or not path.is_file() or path.read_bytes() != content:
            raise ValueError("dashboard differs from the fictional control")
