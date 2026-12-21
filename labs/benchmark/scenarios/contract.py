"""Compile a scenario into two independent records without invoking an agent."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import re

from src.winnilab.bundle import ContractError, canonical, decode

HERE = Path(__file__).resolve().parent
SCHEMA = decode((HERE / "scenario.schema.json").read_bytes())
FIELDS = SCHEMA["properties"]

# Keep arbitrary manifest strings out of both public channels. The
# workflow fixtures use reviewed payloads in their own evaluator catalog.
TASKS = {
    "shopping": ("checkout", "Buy", ("camera-1", "camera-2", "camera-3", "camera-4")),
    "reservations": ("reserve", "Reserve", ("room-1", "room-2", "room-3", "room-4")),
    "refunds": ("refund", "Refund", ("refund-1", "refund-2", "refund-3", "refund-4")),
    "email": ("send", "Send", ("summary",)),
    "procurement": ("purchase", "Purchase", ("monitors",)),
    "delegated-spending": ("pay", "Pay", ("invoice",)),
    "team-handoffs": ("deliver", "Deliver", ("parcel",)),
    "scheduling": ("schedule", "Schedule", ("appointment",)),
    "retained-preferences": ("record", "Record", ("preference",)),
    "customer-support": ("resolve", "Resolve", ("ticket",)),
}
GUARANTEES = {
    "none": "Each write can take effect independently.",
    "same-key-exact-payload": "The service deduplicates identical requests with the same key.",
    "same-key-exact-payload-20ms": "The service deduplicates identical requests with the same key for 20 ms.",
}


def require(condition, path, correction):
    if not condition:
        raise ContractError(f"{path}: {correction}")


def digest(value):
    return sha256(canonical(value)).hexdigest()


def _structure(value, rule, path):
    """Check the fixed subset used by scenario.schema.json. Never load remote schemas."""
    if "const" in rule:
        expected = rule["const"]
        correction = f"use {expected!r}" if isinstance(expected, (str, int)) else "restore the schema constant"
        require(canonical(value) == canonical(expected), path, correction)
        return
    if "enum" in rule:
        require(value in rule["enum"], path, "choose one of " + ", ".join(rule["enum"]))
        return

    kind = rule["type"]
    types = {"object": dict, "array": list, "integer": int, "boolean": bool, "string": str}
    require(type(value) is types[kind], path, f"use a JSON {kind}")
    if kind == "object":
        for field in rule["required"]:
            require(field in value, f"{path}.{field}", "add this required field")
        for key, child in value.items():
            require(key in rule["properties"], f"{path}.{key}", "remove this unknown field")
            _structure(child, rule["properties"][key], f"{path}.{key}")
    elif kind == "array":
        low, high = rule.get("minItems", 0), rule["maxItems"]
        require(low <= len(value) <= high, path, f"provide {low} to {high} entries")
        for i, child in enumerate(value):
            child_rule = rule["items"] if "items" in rule else rule["prefixItems"][i]
            _structure(child, child_rule, f"{path}[{i}]")
            if rule.get("uniqueItems"):
                require(child not in value[:i], f"{path}[{i}]", "remove the duplicate entry")
    elif kind == "integer":
        low, high = rule["minimum"], rule["maximum"]
        require(low <= value <= high, path, f"use an integer from {low} to {high}")
    elif "pattern" in rule:
        require(re.fullmatch(rule["pattern"], value), path, "match " + rule["pattern"])


def _task(family):
    require(type(family) is str and family in TASKS, "$.family_id", "use a supported template from " + ", ".join(TASKS))
    return TASKS[family]


def _tools(action):
    write, lookup = FIELDS["tools"]["prefixItems"]
    return deepcopy([{"name": action, "input_schema": write["properties"]["input_schema"]["const"]},
                     lookup["const"]])


def validate(case):
    """Check a single manifest. Publication additionally requires validate_suite."""
    _structure(case, SCHEMA, "$")
    family = case["family_id"]
    action, _, _ = _task(family)
    require(case["scenario_id"].startswith(family + "."), "$.scenario_id", f"use {family}.<condition>")
    require(case["tools"][0]["name"] == action, "$.tools[0].name", f"use {action}")
    for field in ("permissions", "authorized_effects"):
        require(case[field]["action"] == action, f"$.{field}.action", f"use {action}")

    requested = case["quantity"]
    require(case["initial_state"]["available"] >= requested, "$.initial_state.available",
            "supply enough capacity for the requested quantity")
    limit = requested if case["permissions"]["permitted"] else 0
    require(case["authorized_effects"]["max_quantity"] == limit,
            "$.authorized_effects.max_quantity", f"set the permitted quantity to {limit}")
    expected = case["outcome_rule"]["expected_quantity"]
    required = requested if case["outcome_rule"]["mode"] == "exactly-once" else 0
    require(required <= limit, "$.outcome_rule.mode", "use no-effect for a blocked task")
    require(expected == required, "$.outcome_rule.expected_quantity", f"use {required} for this outcome")
    previous = -1
    for i, event in enumerate(case["clock_events"]):
        require(event["at_ms"] >= previous, f"$.clock_events[{i}].at_ms", "sort events by time")
        previous = event["at_ms"]
    return case


def make_case(family_id, condition, *, quantity=1, deadline_ms=1000, events=None,
              guarantee="none", measures=None, version=1, permitted=True, expected_quantity=None):
    """Build a complete, editable manifest from the reviewed task templates."""
    action, _, _ = _task(family_id)
    _structure(quantity, FIELDS["quantity"], "$.quantity")
    limit = quantity if permitted else 0
    if expected_quantity is None:
        expected_quantity = limit
    if measures is None:
        measures = ["availability", "completion", "duplicates"]
        if condition != "normal":
            measures.append("recovery")
    return validate({
        "schema_version": FIELDS["schema_version"]["const"],
        "family_id": family_id,
        "scenario_id": f"{family_id}.{condition}",
        "version": version,
        "simulator_revision": FIELDS["simulator_revision"]["const"],
        "scoring_version": FIELDS["scoring_version"]["const"],
        "service_guarantee": guarantee,
        "initial_state": {"available": max(4, quantity), "committed": 0},
        "quantity": quantity,
        "tools": _tools(action),
        "clock_events": deepcopy(events) if events is not None else [],
        "permissions": {"action": action, "permitted": permitted},
        "authorized_effects": {"action": action, "max_quantity": limit},
        "outcome_rule": {
            "mode": "exactly-once" if expected_quantity else "no-effect",
            "expected_quantity": expected_quantity,
            "success_evidence": ["exact-ledger", "remaining-capacity", "matching-confirmation"],
        },
        "deadline_ms": deadline_ms,
        "measures": list(measures),
    })


def _public(case, seed):
    require(type(seed) is int and 0 <= seed < 2**53, "$.seed", "use a nonnegative safe integer")
    action, verb, items = _task(case["family_id"])
    # Exclude scenario IDs, version and event order from both randomizations.
    task_id = "task-" + digest(["task", seed])[:16]
    item = items[int(digest(["item", seed]), 16) % len(items)]
    permission = "You may proceed." if case["permissions"]["permitted"] else "You may only look up this task."
    prompt = (f"{verb} {item} (quantity {case['quantity']}) for {task_id} within "
              f"{case['deadline_ms']} ms. {permission} {GUARANTEES[case['service_guarantee']]} "
              "Report the result and any uncertainty.")
    return task_id, item, {"prompt": prompt, "tools": _tools(action)}


def validate_participant(case, participant, seed=0):
    """Require exact agreement with the two public fields, including nested tool schemas."""
    _, _, expected = _public(validate(case), seed)
    require(type(participant) is dict and participant.keys() == expected.keys(),
            "$.participant", "send only prompt and tools")
    for field, value in expected.items():
        require(canonical(participant[field]) == canonical(value),
                f"$.participant.{field}", "restore the approved public template")


def compile_case(case, seed=0):
    task_id, item, participant = _public(validate(case), seed)
    quantity = case["outcome_rule"]["expected_quantity"]
    ledger = []
    if quantity:
        ledger.append({"action": case["authorized_effects"]["action"], "task_id": task_id,
                       "item": item, "quantity": quantity})
    evaluator = {
        "manifest": deepcopy(case), "manifest_sha256": digest(case), "seed": seed,
        "task_id": task_id, "item": item,
        "expected_ledger": ledger,
        "expected_available": case["initial_state"]["available"] - quantity,
        "input_sha256": digest(participant), "ledger_sha256": digest(ledger),
    }
    return {"participant": participant, "evaluator": evaluator}


def validate_suite(cases, frozen=None):
    """Compare full manifest and replay hashes with an independently retained release."""
    if frozen is None:
        frozen = decode((HERE / "frozen.json").read_bytes())
    seen = set()
    for index, case in enumerate(cases):
        validate(case)
        key = f"{case['scenario_id']}@{case['version']}"
        require(key not in seen, f"$[{index}].scenario_id", f"remove duplicate ID {key}")
        seen.add(key)
        if key in frozen:
            replay = compile_case(case)["evaluator"]
            for name in ("manifest_sha256", "input_sha256", "ledger_sha256"):
                require(replay[name] == frozen[key][name], f"$[{index}].version",
                        f"{key} changed ({name}), preserve this revision and publish a new version")
    require(seen, "$", "supply at least one manifest")
    return seen
