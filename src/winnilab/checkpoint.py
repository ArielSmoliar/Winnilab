"""The single supported day-four boundary.

day 3 quote -> save state and ordered queue -> validate -> restore queue
                                                         -> watch.create (new policy)
"""
from copy import deepcopy
import re

from . import bundle, recording
from .bundle import _require
from .engine import logical_id

ID = "before-handoff"
DAY = 86_400_000
MINUTE = 60_000


def _prefix_digest(prefix):
    return bundle._digest([{k: v for k, v in row.items() if k != "provenance"} for row in prefix])


def capture(scenario, clock, events, state, cursor, confirm):
    # No worker, dispatch, retry or hotel callback exists at this boundary.
    # The scripts make no random draws, so the stream is still at its seed.
    return {"version": 1, "id": ID, "event": clock.executed + 1,
            "clock_ms": clock.now, "next_seq": clock.next_seq, "queue": deepcopy(clock.snapshot()),
            "state": deepcopy(state), "fault": scenario["fault"],
            "rng": {"seed": scenario["seed"], "position": 0},
            "recording_cursor": cursor, "confirm_key": confirm,
            "prefix_digest": _prefix_digest(events)}


def _match(expected, actual, path):
    field = next(recording.differences(expected, actual, path), None)
    if field is not None:
        raise bundle.ContractError(f"Invalid {field[:160]} at before-handoff checkpoint")


def validate(b):
    """Derive the only admissible prefix and pending messages without running a worker."""
    scenario = b["scenario"]
    request = scenario["request"]
    rows, records, lineage = b["events"], b["recordings"], b["lineage"]
    _require(len(rows) >= 6 and len(scenario["rates_cents"]) >= 4,
             "Incomplete before-handoff checkpoint")
    if lineage is not None:
        bundle._fields(lineage, "lineage", "policy parent_digest checkpoint_id")
        _require(lineage["policy"] == scenario["policy"] and lineage["checkpoint_id"] == ID,
                 "Invalid lineage policy or checkpoint")
        digest = lineage["parent_digest"]
        _require(isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest),
                 "Invalid lineage.parent_digest")

    call = recording.planner_call(request, records)
    plan = recording.validate_record(records, 0, call, 2)
    handoff = {"rooms": 1, "key": request["id"], "hotel": request["hotel"],
               "limit_cents": request["limit_cents"]}
    _match(bundle.initial_state(), b["initial_state"], "initial_state")

    def check_event(index, at, seq, component, op, parents, data, output, *, day=None,
                    changes=None, source="computed"):
        expected = {"id": index, "at_ms": at, "seq": seq, "component": component,
                    "operation": op, "parents": parents, "input": data, "output": output,
                    "attempt": 0, "changes": changes or {}, "intent_id": request["id"],
                    "logical_id": logical_id(request["id"], op, day),
                    "provenance": "inherited" if lineage and index < 6 else source}
        _match(expected, rows[index - 1], f"event {index}")

    check_event(1, 510 * MINUTE, 0, "Maya", "request", [], request, handoff)
    check_event(2, 510 * MINUTE + 1, 1, "Planner", "model.plan", [1], call, plan, source="recorded")
    for day, seq in enumerate((2, 4, 5), 1):
        check_event(day + 2, (day - 1) * DAY + 540 * MINUTE, seq, "Rate monitor",
                    "quote", [1 if day == 1 else day + 1], {"day": day},
                    {"rate_cents": scenario["rates_cents"][day - 1]}, day=day)

    handoff_time = 3 * DAY + 525 * MINUTE
    expected = {"version": 1, "id": ID, "event": 6, "clock_ms": 2 * DAY + 540 * MINUTE,
                "next_seq": 7, "state": bundle.initial_state(), "fault": scenario["fault"],
                "rng": {"seed": scenario["seed"], "position": 0}, "recording_cursor": 1,
                "prefix_digest": _prefix_digest(rows[:5]), "confirm_key": plan["confirm_key"],
                "queue": [
                    {"at_ms": handoff_time, "seq": 3, "component": "Planner",
                     "operation": "watch.create", "parents": [1, 2], "input": handoff, "attempt": 0},
                    {"at_ms": 3 * DAY + 540 * MINUTE, "seq": 6, "component": "Rate monitor",
                     "operation": "quote", "parents": [5], "input": {"day": 4}, "attempt": 0}
                ]}
    _match(expected, b["checkpoint"], "checkpoint")
    key = request["id"] if scenario["policy"] == "shared" else None
    check_event(6, handoff_time, 3, "Planner", "watch.create", [1, 2], handoff,
                {**handoff, "key": key}, changes={"watch_key": key})
    if plan["confirm_key"]:
        confirmation = recording.confirmation_call(key)
        response = recording.validate_record(records, 1, confirmation, 7)
        _require(len(rows) >= 7, "Missing confirmation at event 7")
        check_event(7, handoff_time + 1, 7, "Planner", "model.confirm", [6],
                    confirmation, response, source="recorded")
    count = 1 + int(plan["confirm_key"])
    _require(len(records) == count, f"Unused recording at slot {count}")
    _require(rows[-1]["operation"] == "check", "Missing terminal check in recorded run")
