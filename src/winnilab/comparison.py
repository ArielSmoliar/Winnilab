"""Align validated runs by causal operation identity, independent of row numbers."""
from hashlib import sha256

from . import bundle


def outcome(run):
    state = run["initial_state"].copy()
    calls = 0
    for event in run["events"]:
        calls += event["operation"] == "reserve.send"
        state.update(event["changes"])
    return {"rooms": len(state["rooms"]), "receipt": state["receipt"], "calls": calls,
            "status": run["checks"]["status"], "policy": run["scenario"]["policy"]}


def _first(a, b, field):
    if isinstance(a, dict) and isinstance(b, dict):
        for key in sorted(a.keys() | b.keys()):
            name = f"{field}.{key}"
            if key not in a or key not in b:
                return name, a.get(key, "<missing>"), b.get(key, "<missing>")
            diff = _first(a[key], b[key], name)
            if diff:
                return diff
    elif isinstance(a, list) and isinstance(b, list):
        for i, (left, right) in enumerate(zip(a, b)):
            diff = _first(left, right, f"{field}[{i}]")
            if diff:
                return diff
        if len(a) != len(b):
            return field + ".length", len(a), len(b)
    elif type(a) is not type(b) or a != b:
        return field, a, b
    return None


def compare(parent, child):
    bundle.validate_bundle(parent)
    bundle.validate_bundle(child)
    left, right = ({e["logical_id"]: e for e in run["events"]} for run in (parent, child))
    unmatched = {"parent": [key for key in left if key not in right],
                 "child": [key for key in right if key not in left]}
    first = None
    for key, event in left.items():
        if key not in right:
            continue
        other = right[key]
        for field in ("input", "output", "changes", "component", "operation", "attempt",
                      "intent_id", "at_ms", "parents"):
            if field == "parents":
                a = [parent["events"][n - 1]["logical_id"] for n in event[field]]
                b = [child["events"][n - 1]["logical_id"] for n in other[field]]
            else:
                a, b = event[field], other[field]
            diff = _first(a, b, field)
            if diff:
                name, before, after = diff
                first = {"logical_id": key, "event": event["id"], "field": name,
                         "before": before, "after": after}
                break
        if first:
            break
    return {"equal": parent["behavior_digest"] == child["behavior_digest"],
            "child_sha256": sha256(bundle.canonical(child)).hexdigest(),
            "parent": outcome(parent), "child": outcome(child),
            "first": first, "unmatched": unmatched}
