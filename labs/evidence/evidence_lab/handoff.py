"""Data-only handoffs. Verification recomputes the result from the two records."""
from copy import deepcopy
from pathlib import Path

from regression import archive
from regression.handlers import HANDLERS
from winnilab import bundle
from winnilab.cli import _difference

from .model import analyze, case_at

MAX_FILE = 64 * 1024


def read(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_FILE + 1)
    if len(raw) > MAX_FILE:
        raise ValueError("Each input must fit within 64 KiB")
    return bundle.decode(raw)


def build(caller, ledger, settings):
    """Keep observations, policy assumptions and derived results distinguishable."""
    report = analyze(caller, ledger, settings)
    return {"version": 1, "caller": deepcopy(caller), "ledger": deepcopy(ledger),
            "settings": dict(settings), "report": report}


def verify(saved):
    """Accept only the current format and a field-exact recalculation."""
    if (type(saved) is not dict or saved.keys() != {"version", "caller", "ledger", "settings", "report"}
            or type(saved["version"]) is not int or saved["version"] != 1):
        raise ValueError("Expected an Evidence Lab v1 handoff")
    expected = build(saved["caller"], saved["ledger"], saved["settings"])
    changed = _difference(expected, saved, "handoff")
    if changed:
        raise ValueError(f"Recalculation differs at {changed}")
    return expected


def extract(saved, handler, arrival_ms=None):
    """Turn one possible timing into an exact M7 replay, never an observed timestamp."""
    data = verify(saved)
    if not data["report"]["matched"]:
        raise ValueError("No compatible arrival to extract")
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("Choose a built-in handler")
    if arrival_ms is None:
        arrival_ms = data["report"]["strategies"][handler]["first_failure_ms"]
        if arrival_ms is None:
            raise ValueError("No failure in this window. Specify an arrival with --at-ms")
    case = case_at(data["caller"], data["ledger"], data["settings"], arrival_ms)
    return archive(case, handler)
