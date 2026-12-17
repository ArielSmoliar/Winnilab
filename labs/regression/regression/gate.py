"""Keep exact archive verification separate from a candidate's business result."""
from winnilab import bundle
from winnilab.cli import _difference

from .engine import run, validate
from .handlers import HANDLERS


def read_case(data):
    """Accept independent inputs or extract them from a *verified* portable run."""
    if isinstance(data, dict) and "result" in data:
        replay(data)
        return data["case"]
    validate(data)
    return data


def archive(case, name):
    """JSON can only select a built-in example, never a path or callable."""
    validate(case)
    if not isinstance(name, str) or name not in HANDLERS:
        raise ValueError("Unknown built-in handler")
    return {"case": dict(case), "handler": name, "result": run(case, HANDLERS[name])}


def replay(saved):
    """Recompute the entire example and require type- and field-exact evidence."""
    if not isinstance(saved, dict) or saved.keys() != {"case", "handler", "result"}:
        raise ValueError("Expected a saved run with case, handler and result")
    expected = archive(saved["case"], saved["handler"])
    difference = _difference(expected, saved, "archive")
    if difference:
        raise ValueError(f"Replay mismatch at {difference}")
    return expected["result"]


def check(case, handler):
    """Judge a trusted Python callable using the service's final state."""
    validate(case)
    result = run(case, handler)
    rows = result["ledger"]
    matches = (len(rows) == 1 and rows[0]["amount_cents"] == case["amount_cents"]
               and result["receipt"] == rows[0]["id"]
               and result["receipt"] in result["received_ids"])
    if result["status"] != ("pass" if matches else "fail"):
        raise ValueError("Inconsistent ledger and verdict")
    return result


def reproduce(case, handler, observed):
    """Compare a trusted handler with separately supplied, normalized evidence."""
    result = check(case, handler)
    actual = {
        "returned_ms": result["returned_ms"],
        "receipt": result["receipt"],
        "ledger": [{k: row[k] for k in ("at_ms", "id", "amount_cents")}
                   for row in result["ledger"]],
    }
    bundle.canonical(observed)
    difference = _difference(actual, observed, "observed")
    if difference:
        raise ValueError(f"Incident not reproduced at {difference}")
    return result


def grid():
    """The order is stable for the browser, CLI evidence and independent tests."""
    for fault in ("late", "lost", "dropped", "none"):
        for arrival in ((200, 260, 370, 560) if fault == "late" else (20,)):
            for ttl in (150, 300):
                yield {"version": 1, "id": "refund-482", "amount_cents": 4800,
                       "fault": fault, "arrival_ms": arrival, "timeout_ms": 100,
                       "ttl_ms": ttl, "deadline_ms": 400}
