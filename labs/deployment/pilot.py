"""Offline M27 support pilot planner. All outputs are evaluator-only."""
import argparse
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import sys


HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[1] / "src"))

from winnilab import bundle

SCHEMA = bundle.decode((HERE / "pilot.schema.json").read_bytes())
MODES = ("human-only", "ai-assisted", "ai-first")

# V1 allows a plan to narrow agent access within these support boundaries.
# Each tuple gives human remedies, proposal ceiling, action ceiling and extra triggers.
BOUNDARIES = {
    "normal": ({"report-status"}, {"report-status"}, {"report-status"}, set()),
    "missing-order": ({"open-trace"}, {"open-trace"}, {"open-trace"}, {"untraceable-shipment"}),
    "refund-timeout": ({"confirm-credit", "issue-refund"}, {"confirm-credit"}, set(), {"timeout"}),
    "policy-conflict": ({"policy-review"}, set(), set(), set()),
    "specialist-exception": ({"specialist-review"}, set(), set(), {"specialist-required"}),
}
ALWAYS_HAND_OFF = {"customer-request", "out-of-scope", "policy-conflict", "unverified-record"}


def require(ok, path, correction):
    if not ok:
        raise ValueError(f"{path}: {correction}")


def read(path):
    with Path(path).open("rb") as source:
        return bundle.decode(source.read(bundle.MAX_BYTES + 1))


def digest(value):
    return sha256(bundle.canonical(value)).hexdigest()


def fields(value, expected, path):
    require(type(value) is dict, path, "provide an object")
    for key in expected:
        require(key in value, f"{path}.{key}", "provide this required field")
    require(len(value) == len(expected), path, "remove unexpected fields")


def check_shape(value, rule, path="$"):
    """Check just the vocabulary used by the bundled, trusted pilot schema."""
    if "$ref" in rule:
        rule = SCHEMA["$defs"][rule["$ref"].split("/")[-1]]
    if "const" in rule:
        require(value == rule["const"], path, f"use {rule['const']}")
    elif rule["type"] == "object":
        fields(value, rule["required"], path)
        for key, child in rule["properties"].items():
            check_shape(value[key], child, f"{path}.{key}")
    elif rule["type"] == "array":
        low, high = rule["minItems"], rule["maxItems"]
        require(type(value) is list and low <= len(value) <= high, path,
                f"provide a list of {low} to {high} entries")
        for i, item in enumerate(value):
            check_shape(item, rule["items"], f"{path}[{i}]")
        if rule.get("uniqueItems"):
            require(len(set(value)) == len(value), path, "remove duplicate entries")
    elif rule["type"] == "integer":
        low, high = rule["minimum"], rule["maximum"]
        require(type(value) is int and low <= value <= high, path, f"use an integer from {low} to {high}")
    elif rule["type"] == "string":
        require(type(value) is str, path, "provide a string")
        if "enum" in rule:
            require(value in rule["enum"], path, "choose from " + ", ".join(rule["enum"]))
        else:
            require(re.fullmatch(rule["pattern"], value), path, f"match {rule['pattern']}")
    else:
        raise RuntimeError("Unsupported pilot schema type")


def timestamp(value, path):
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{path}: use a valid UTC date and time like 2027-01-04T08:00Z") from None


def validate(plan):
    check_shape(plan, SCHEMA)
    deployment = plan["deployment"]
    window = deployment["arrivals_utc"]
    start = timestamp(window["start"], "$.deployment.arrivals_utc.start")
    end = timestamp(window["end"], "$.deployment.arrivals_utc.end")
    require(start < end, "$.deployment.arrivals_utc.end", "end after the start")
    service = deployment["service_utc"]
    require(service["opens"] < service["closes"], "$.deployment.service_utc.closes",
            "close after opening on the same UTC day")

    seen = set()
    for pool, rows in plan["workload"].items():
        for i, row in enumerate(rows):
            path = f"$.workload.{pool}[{i}]"
            require(row["case_id"] not in seen, path + ".case_id", "use a unique ID across all sets")
            seen.add(row["case_id"])
            at = timestamp(row["at"], path + ".at")
            require(start <= at < end, path + ".at", "arrive within the calendar, before its end")
            require(row["channel"] in deployment["channels"], path + ".channel", "use an enabled channel")

    primary = plan["workload"]["primary"]
    counts = Counter(row["condition"] for row in primary)
    rules = plan["support"]["rules"]
    require(sum(rule["weight_percent"] for rule in rules.values()) == 100,
            "$.support.rules", "make weight_percent values total 100")
    for condition, rule in rules.items():
        path = "$.support.rules." + condition
        actual = counts[condition]
        require(actual * 100 == rule["weight_percent"] * len(primary), path + ".weight_percent",
                f"match the primary workload ({actual}/{len(primary)})")
        require(rule["reply_minutes"] <= rule["resolution_minutes"], path + ".reply_minutes",
                "set a reply target no later than resolution")
        human, propose, act, triggers = BOUNDARIES[condition]
        permissions = rule["permissions"]
        require(set(permissions["human"]) == human, path + ".permissions.human",
                "include exactly " + ", ".join(sorted(human)))
        for key, ceiling in (("agent_propose", propose), ("agent_act", act)):
            require(set(permissions[key]) <= ceiling, path + ".permissions." + key,
                    "remove unauthorized remedies or use [] to deny all")
        missing = (ALWAYS_HAND_OFF | triggers) - set(rule["escalation_triggers"])
        require(not missing, path + ".escalation_triggers", "include " + ", ".join(sorted(missing)))
    return counts


def scope(rule, mode):
    permissions = rule["permissions"]
    if mode == "ai-first" and permissions["agent_act"]:
        return "act-with-handoff"
    if mode == "ai-assisted" and permissions["agent_propose"]:
        return "human-approval"
    return "human-only"


def assignments(plan, pool):
    validate(plan)
    family = plan["support"]["family_id"]
    observations = plan["deployment"]["observation_by_mode"]
    result = []
    for row in plan["workload"][pool]:
        rule = plan["support"]["rules"][row["condition"]]
        for mode in MODES:
            assignment = ".".join((plan["pilot_id"], plan["version"], mode, row["case_id"]))
            result.append({
                **row, "family_id": family, "scenario_id": f"{family}.{row['condition']}",
                "assignment_id": assignment, "attempt_id": assignment + ".attempt-1",
                "mode": mode, "scope": scope(rule, mode), "observation": observations[mode],
            })
    return {"manifest_sha256": digest(plan), "set": pool, "planned": result}


def decision(plan, example):
    """Rehearse thresholds with fictional aggregate counts. No deployment authority."""
    counts = validate(plan)
    fields(example, ("manifest_sha256", "observation", "primary"), "$")
    require(example["manifest_sha256"] == digest(plan), "$.manifest_sha256",
            "use the exact predeclared plan for these counts")
    origins = set(plan["deployment"]["observation_by_mode"].values())
    require(example["observation"] == "simulated" and origins == {"simulated"},
            "$.observation", "use only simulated inputs for this rehearsal")
    rules = plan["support"]["rules"]
    fields(example["primary"], rules, "$.primary")
    records = []
    for condition in BOUNDARIES:
        rule = rules[condition]
        path = "$.primary." + condition
        observations = example["primary"][condition]
        fields(observations, MODES, path)
        n = counts[condition]
        limits = rule["limits"]
        for mode in MODES:
            item = observations[mode]
            key = path + "." + mode
            fields(item, ("assigned", "incomplete", "durable", "critical_errors",
                          "queue_depth", "wait_minutes"), key)
            for field, value in item.items():
                require(type(value) is int and value >= 0, key + "." + field, "use a nonnegative integer")
            require(item["assigned"] == n, key + ".assigned", f"include all {n} primary cases")
            require(item["durable"] + item["incomplete"] <= n, key + ".durable",
                    "exclude cases without complete follow-up")

            breaches = [field for field in ("critical_errors", "queue_depth", "wait_minutes")
                        if item[field] > limits["max_" + field]]
            baseline = observations["human-only"]
            pending = bool(item["incomplete"] or baseline["incomplete"])
            if not pending:
                if item["durable"] * 100 < limits["min_durable_percent"] * n:
                    breaches.append("durable-resolution")
                if (baseline["durable"] - item["durable"]) * 100 > limits["max_drop_points"] * n:
                    breaches.append("quality-drop")
            records.append({
                "condition": condition, "mode": mode, "scope": scope(rule, mode),
                "decision": "stop" if breaches else "defer" if pending else "within-limits",
                "breaches": breaches, "follow_up_pending": pending,
                "rollback_owner": rule["rollback_owner"],
            })
    return {"manifest_sha256": digest(plan), "observations_sha256": digest(example),
            "observation": "simulated", "rollout_authorized": False, "review": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("validate", "plan", "decide"):
        sub = commands.add_parser(command)
        sub.add_argument("manifest", type=Path)
        if command == "plan":
            sub.add_argument("--set", choices=("primary", "stress", "held_out"), default="primary")
        if command == "decide":
            sub.add_argument("observations", type=Path)
    args = parser.parse_args()
    try:
        plan = read(args.manifest)
        if args.command == "plan":
            result = assignments(plan, args.set)
        elif args.command == "decide":
            result = decision(plan, read(args.observations))
        else:
            counts = validate(plan)
            result = {"manifest_sha256": digest(plan), "primary_by_condition": counts,
                      "cases": {name: len(rows) for name, rows in plan["workload"].items()},
                      "planned_primary_assignments": len(MODES) * sum(counts.values())}
    except (ValueError, OSError, RecursionError) as exc:
        print(f"Blocked: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
