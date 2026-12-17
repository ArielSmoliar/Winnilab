"""Match normalized observations and replay every compatible millisecond in M7."""
import re

import regression
from regression.handlers import HANDLERS


def _fields(obj, path, names):
    if type(obj) is not dict:
        raise ValueError(f"{path}: expected an object")
    expected = names.split()
    for field in expected:
        if field not in obj:
            raise ValueError(f"{path}.{field}: required")
    for field in obj:
        if field not in expected:
            raise ValueError(f"{path}.{str(field)[:64]}: unexpected field")


def _number(value, path):
    if type(value) is not int or not 1 <= value <= 1_000_000:
        raise ValueError(f"{path}: expected an integer from 1 to 1000000")


def _validate(caller, ledger, settings):
    _fields(caller, "caller", "id amount_cents timeout_ms returned_ms receipt")
    _fields(ledger, "ledger", "id retry original")
    _fields(ledger["retry"], "ledger.retry", "at_ms amount_cents receipt")
    _fields(ledger["original"], "ledger.original", "earliest_ms latest_ms amount_cents receipt")
    _fields(settings, "settings", "ttl_ms deadline_ms")
    for path, obj in (("caller", caller), ("ledger", ledger)):
        if type(obj["id"]) is not str or not re.fullmatch("[a-z][a-z0-9-]{0,39}", obj["id"]):
            raise ValueError(f"{path}.id: invalid request id")
    for path, obj in (("caller", caller), ("ledger.retry", ledger["retry"]),
                      ("ledger.original", ledger["original"]), ("settings", settings)):
        for field, value in obj.items():
            if field == "receipt":
                if type(value) is not str or not re.fullmatch("R-[1-9][0-9]{0,3}", value):
                    raise ValueError(f"{path}.receipt: expected R-1 through R-9999")
            elif field != "id":
                _number(value, f"{path}.{field}")
    if caller["timeout_ms"] <= 10:
        raise ValueError("caller.timeout_ms: must exceed 10")
    if settings["deadline_ms"] <= caller["timeout_ms"]:
        raise ValueError("settings.deadline_ms: must exceed caller.timeout_ms")
    original = ledger["original"]
    width = original["latest_ms"] - original["earliest_ms"] + 1
    if not 1 <= width <= 1001:
        raise ValueError("ledger.original.latest_ms: expected 1 to 1001 points from earliest_ms")


def _window(caller, ledger, settings):
    _validate(caller, ledger, settings)
    retry, original = ledger["retry"], ledger["original"]
    retry_ms = caller["timeout_ms"] + 10
    amount = caller["amount_cents"]
    end = original["latest_ms"]
    # Only reject evidence that contradicts the observed retry-first ordering.
    conflicts = [path for path, mismatch in (
        ("ledger.id", ledger["id"] != caller["id"]),
        ("caller.returned_ms", caller["returned_ms"] != retry_ms),
        ("caller.receipt", caller["receipt"] != "R-1"),
        ("ledger.retry.at_ms", retry["at_ms"] != retry_ms),
        ("ledger.retry.amount_cents", retry["amount_cents"] != amount),
        ("ledger.retry.receipt", retry["receipt"] != "R-1"),
        ("ledger.original.amount_cents", original["amount_cents"] != amount),
        ("ledger.original.receipt", original["receipt"] != "R-2"),
        ("ledger.original.latest_ms", end <= retry_ms),
    ) if mismatch]
    start = max(original["earliest_ms"], retry_ms + 1)
    return range(start, end + 1) if not conflicts else range(0), conflicts


def _reconstruct(caller, ledger, settings, arrival_ms):
    case = {"version": 1, "id": caller["id"], "amount_cents": caller["amount_cents"],
            "fault": "late", "arrival_ms": arrival_ms, "timeout_ms": caller["timeout_ms"],
            **settings}
    original = regression.check(case, HANDLERS["original"])
    # Verify the actual caller response and both durable rows before comparing fixes.
    actual = [(r["at_ms"], r["amount_cents"], r["id"]) for r in original["ledger"]]
    expected = [(ledger["retry"]["at_ms"], ledger["retry"]["amount_cents"], ledger["retry"]["receipt"]),
                (arrival_ms, ledger["original"]["amount_cents"], ledger["original"]["receipt"])]
    if (original["returned_ms"] != caller["returned_ms"] or original["receipt"] != caller["receipt"]
            or actual != expected):
        raise ValueError(f"Original handler did not reproduce the evidence at {arrival_ms} ms")
    return case, original


def case_at(caller, ledger, settings, arrival_ms):
    """Return a replayable M7 input only after reproducing the incident."""
    arrivals, conflicts = _window(caller, ledger, settings)
    _number(arrival_ms, "arrival_ms")
    if conflicts:
        raise ValueError("Incompatible evidence: " + ", ".join(conflicts))
    if arrival_ms not in arrivals:
        raise ValueError("arrival_ms: outside the compatible evidence window")
    return _reconstruct(caller, ledger, settings, arrival_ms)[0]


def _sweep(caller, ledger, settings, arrivals, handlers):
    summaries = {name: {"passed": 0, "failed": 0, "first_failure_ms": None,
                        "max_return_ms": 0, "failure_ranges": []} for name in handlers}
    for arrival in arrivals:
        case, original = _reconstruct(caller, ledger, settings, arrival)
        for name, handler in handlers.items():
            result = original if handler is HANDLERS["original"] else regression.check(case, handler)
            summary = summaries[name]
            summary["max_return_ms"] = max(summary["max_return_ms"], result["returned_ms"])
            if result["status"] == "pass":
                summary["passed"] += 1
                continue
            summary["failed"] += 1
            ranges = summary["failure_ranges"]
            if not ranges:
                summary["first_failure_ms"] = arrival
            if ranges and ranges[-1][1] + 1 == arrival:
                ranges[-1][1] = arrival
            else:
                ranges.append([arrival, arrival])
    return summaries


def analyze(caller, ledger, settings):
    arrivals, conflicts = _window(caller, ledger, settings)
    original = ledger["original"]
    return {"tested": original["latest_ms"] - original["earliest_ms"] + 1,
            "matched": len(arrivals), "first_ms": arrivals[0] if arrivals else None,
            "last_ms": arrivals[-1] if arrivals else None, "conflicts": conflicts,
            "strategies": _sweep(caller, ledger, settings, arrivals, HANDLERS) if arrivals else {}}


def evaluate(caller, ledger, settings, handler):
    """Evaluate a trusted Python callable. Evidence files cannot name or supply code."""
    arrivals, conflicts = _window(caller, ledger, settings)
    if conflicts:
        raise ValueError("Incompatible evidence: " + ", ".join(conflicts))
    if not callable(handler):
        raise ValueError("handler: expected a trusted Python callable")
    return _sweep(caller, ledger, settings, arrivals, {"candidate": handler})["candidate"]
