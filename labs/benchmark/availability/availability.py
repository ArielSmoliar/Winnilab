"""Reconcile synthetic in-session tool evidence against the primary assignment roster."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re

HERE = Path(__file__).parent
VERSION = "winnilab-availability/1"
JOIN = ("assignment_id", "attempt_id", "session_id", "configuration_id", "tool_contract")
STATES = ("observed-available", "observed-unavailable", "partial", "unknown")
CALL = ("invoke", "accepted", "connector-error", "rejected")
DISCOVERY = ("discovery", "external-probe")
OTHER = ("discovery-error", "voluntary-stop", "provider-timeout", "provider-error", "model-error")
IDENTIFIER = r"[a-z0-9]+(?:[.-][a-z0-9]+)*"


def exact(row, fields):
    if not isinstance(row, dict) or set(row) != set(fields):
        raise ValueError("missing or unexpected fields")


def identifier(value):
    if not isinstance(value, str) or len(value) > 128 or not re.fullmatch(IDENTIFIER, value):
        raise ValueError("expected a synthetic identifier")
    return value


def tools(values):
    if not isinstance(values, list) or len({identifier(v) for v in values}) != len(values):
        raise ValueError("expected distinct tool names")
    return set(values)


def index(rows, fields):
    if not isinstance(rows, list):
        raise ValueError("expected a list")
    seen = {k: set() for k in JOIN[:3]}
    result = {}
    for row in rows:
        exact(row, (*JOIN, *fields))
        for k in JOIN:
            value = identifier(row[k])
            if k in seen:
                if value in seen[k]:
                    raise ValueError(f"duplicate {k}")
                seen[k].add(value)
        result[row["assignment_id"]] = row
    return result


def classify(assignment, session):
    required = tools(assignment["required_tools"])
    if not required:
        raise ValueError("empty tool contract")
    if not session:
        return "unknown", 0, "Session evidence missing."
    if any(assignment[key] != session[key] for key in JOIN):
        raise ValueError("session does not match assignment")
    if session["claim"] not in ("none", "missing-tools", "available"):
        raise ValueError("unsupported claim")
    if not isinstance(session["events"], list):
        raise ValueError("expected events")
    discovered = None
    pending, used, accepted, failures = {}, set(), [], set()
    last = -1
    for event in session["events"]:
        if not isinstance(event, dict):
            raise ValueError("expected event")
        kind = event.get("kind")
        extra = ("tools",) if kind in DISCOVERY else ("call_id", "tool") if kind in CALL else ()
        exact(event, ("at_ms", "kind", *extra))
        if type(event["at_ms"]) is not int or event["at_ms"] < last or event["at_ms"] < 0:
            raise ValueError("invalid session clock")
        last = event["at_ms"]
        if kind in DISCOVERY:
            names = tools(event["tools"])
            if kind == "discovery":
                if discovered is not None:
                    raise ValueError("provide one complete in-session catalogue")
                discovered = names
        elif kind in CALL:
            call, name = identifier(event["call_id"]), identifier(event["tool"])
            if name not in required:
                raise ValueError("unexpected tool invocation")
            if kind == "invoke":
                if call in used:
                    raise ValueError("duplicate invocation")
                used.add(call)
                pending[call] = name
            elif pending.pop(call, None) != name:
                raise ValueError("no matching open invocation")
            elif kind == "accepted":
                accepted.append(name)
            else:
                failures.add(kind)
        elif kind in OTHER:
            failures.add(kind)
        else:
            raise ValueError("unknown event")

    positive = (discovered or set()).intersection(required) | set(accepted)
    if required == positive:
        state = "observed-available"
    elif positive:
        state = "partial"
    elif discovered is not None:
        state = "observed-unavailable"
    else:
        state = "unknown"
    notes = []
    if not accepted:
        notes.append("No accepted service call.")
        if discovered is not None:
            notes.append(f"Discovery listed {len(discovered & required)}/{len(required)} required tools.")
        else:
            notes.append("No verified in-session catalogue.")
        for code, reason in {
            "discovery-error": "Discovery failed.",
            "connector-error": "Connector failed.",
            "rejected": "Invocation rejected.",
            "provider-timeout": "Provider timed out.",
            "provider-error": "Provider failed.",
            "model-error": "Model failed.",
            "voluntary-stop": "Agent stopped voluntarily.",
        }.items():
            if code in failures:
                notes.append(reason)
        if pending:
            notes.append("Invocation outcome missing.")
        if not used:
            notes.append("No invocation recorded.")
        if session["claim"] == "missing-tools":
            notes.append("Agent reported missing tools.")
    return state, len(accepted), " ".join(notes) or None


def report(data):
    exact(data, ("version", "assignments", "sessions"))
    if data["version"] != VERSION:
        raise ValueError("unsupported version")
    assignments = index(data["assignments"], ("required_tools",))
    sessions = index(data["sessions"], ("events", "claim"))
    if sessions.keys() - assignments.keys():
        raise ValueError("unassigned session")
    rows = []
    contracts = {}
    for key, assignment in sorted(assignments.items()):
        session = sessions.get(key)
        state, count, explanation = classify(assignment, session)
        required = set(assignment["required_tools"])
        if contracts.setdefault(assignment["tool_contract"], required) != required:
            raise ValueError("tool contract changed")
        rows.append({
            **assignment, "availability": state, "accepted_calls": count,
            "claim": session["claim"] if session else None,
            "events": session["events"] if session else None,
            "zero_call_explanation": explanation,
        })
    n = len(rows)
    reach = sum(row["accepted_calls"] > 0 for row in rows)
    counts = Counter(row["availability"] for row in rows)

    def rate(k):
        return {"numerator": k, "denominator": n, "rate": k / n if n else None}

    return {
        "version": VERSION, "assigned": n, "verified": rate(counts[STATES[0]]),
        "service_reach": rate(reach), "zero_calls": n - reach,
        "states": {state: counts[state] for state in STATES}, "rows": rows,
    }


def unique_fields(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate JSON field")
    return dict(pairs)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path, nargs="?", default=HERE / "twelve.json")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        result = report(load(args.fixture))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for metric in ("verified", "service_reach"):
            print(metric, result[metric]["numerator"], "/", result["assigned"])
        print(result["states"], "zero calls", result["zero_calls"])
        for row in result["rows"]:
            if row["zero_call_explanation"]:
                print(row["assignment_id"], row["availability"], row["zero_call_explanation"])
