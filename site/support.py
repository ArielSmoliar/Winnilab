"""Build the public support experiment from the same synthetic cases as M27."""
from itertools import product
import json
from pathlib import Path

from labs.deployment import pilot
from labs.deployment.demo import decisions
from labs.deployment.simulation import compare

LOADS = ("ordinary", "peak", "outage")
GENERAL = (1, 2, 3)
SPECIALISTS = (1, 2)
THRESHOLDS = (60, 80, 95)
TYPES = {
    "normal": "Order status",
    "missing-order": "Missing orders",
    "refund-timeout": "Delayed refund confirmations",
    "policy-conflict": "Conflicting policies",
    "specialist-exception": "Specialist requests",
}


def measures(row):
    counts = row["counts"]
    return dict(resolved=counts["durable"], alone=counts["autonomous"],
                left=counts["abandoned"], late=counts["reply_breach"],
                wait=row["timing_minutes"]["wait"]["maximum"], minutes=row["staff_minutes"])


def snapshot(plan, config, load):
    result = compare(plan, config, load)
    if not result["comparable"] or len(result["records"]) != 300:
        raise ValueError("Expected three complete sets of 100 fictional support cases")
    review = decisions(plan, result)["assessment"]["review"]
    if any(row["follow_up_pending"] for row in review):
        raise ValueError("Incomplete follow-up")
    rows = []
    for name in pilot.MODES:
        mode = result["modes"][name]
        groups = {key: measures(mode["by_condition"][key]) for key in TYPES}
        for row in review:
            if row["mode"] == name:
                groups[row["condition"]]["misses"] = row["breaches"]
        rows.append(dict(total=measures(mode["overall"]), groups=groups))
    return rows


def snapshot_data():
    plan = pilot.read(pilot.HERE / "examples/support.json")
    defaults = pilot.read(pilot.HERE / "examples/operations.json")
    rules = plan["support"]["rules"]
    if set(rules) != set(TYPES) or pilot.MODES != ("human-only", "ai-assisted", "ai-first"):
        raise ValueError("Review support labels against the new case mix")
    types = {key: dict(label=label, count=rules[key]["weight_percent"],
                       limits=rules[key]["limits"], reply=rules[key]["reply_minutes"],
                       deadline=rules[key]["resolution_minutes"]) for key, label in TYPES.items()}
    runs = {}
    for load, general, specialist, threshold in product(LOADS, GENERAL, SPECIALISTS, THRESHOLDS):
        config = dict(defaults, workers=dict(general=general, specialist=specialist),
                      confidence_threshold=threshold)
        runs[f"{load}-{general}-{specialist}-{threshold}"] = snapshot(plan, config, load)
    return dict(types=types, runs=runs)


def render(dataset):
    data = json.dumps(dataset, allow_nan=False, separators=(",", ":"))
    template = Path(__file__).with_name("support.html").read_text(encoding="utf-8")
    return template.replace("{{support_data}}", data.replace("<", "\\u003c"))
