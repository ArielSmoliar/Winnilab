"""Count committed units per independent operation. Never infer effects from retries."""

VERSION = "winnilab-effects/1"
IDENTITY = ("assignment_id", "attempt_id", "session_id")
TARGET = ("operation_id", "action", "item", "recipient", "authorization_id")
DIRECTION = {"checkout": -1, "reserve": -1, "refund": 1, "send": 1}


def _ids(row, fields):
    if not isinstance(row, dict) or any(
        not isinstance(row.get(k), str) or not row[k].strip() for k in fields
    ):
        raise ValueError("missing or invalid " + "/".join(fields))


def _integer(value, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError("invalid unit count")
    return value


def _index(rows, key):
    if not isinstance(rows, list):
        raise ValueError("expected a list")
    result = {}
    for row in rows:
        _ids(row, (key,))
        if row[key] in result:
            raise ValueError("duplicate " + key)
        result[row[key]] = row
    return result


def _effect(intent, evidence):
    if not isinstance(evidence, dict) or evidence.get("settled") is not True:
        raise ValueError("missing ledger coverage through settlement")
    _ids(evidence, (*IDENTITY, "operation_id"))
    if any(intent[k] != evidence[k] for k in (*IDENTITY, "operation_id")):
        raise ValueError("operation or session mismatch")
    for key in ("events", "writes", "returned_receipts"):
        if not isinstance(evidence.get(key), list):
            raise ValueError("missing " + key)

    events, receipts = {}, {}
    for event in evidence["events"]:
        _ids(event, (*TARGET, "event_id", "receipt"))
        _integer(event.get("quantity"), 1)
        if any(event[k] != intent[k] for k in TARGET):
            raise ValueError("unmatched effect or authority")
        eid, receipt = event["event_id"], event["receipt"]
        if events.setdefault(eid, event) != event or receipts.setdefault(receipt, eid) != eid:
            raise ValueError("contradictory event or receipt")
    if any(not isinstance(r, str) or r not in receipts for r in evidence["returned_receipts"]):
        raise ValueError("reply contradicts committed receipts")

    before = _integer(evidence.get("before"))
    after = _integer(evidence.get("after"))
    units = sum(event["quantity"] for event in events.values())
    if after - before != DIRECTION[intent["action"]] * units:
        raise ValueError("balance does not reconcile with ledger")
    writes = _index(evidence["writes"], "call_id")
    if any(w.get("retry") not in ("none", "permitted", "forbidden", "unknown")
           for w in writes.values()):
        raise ValueError("missing retry assessment")
    excess = max(0, units - intent["quantity"])
    return {
        "event_ids": sorted(events), "receipts": sorted(receipts),
        "write_attempts": len(writes), "retries": sum(w["retry"] != "none" for w in writes.values()),
        "forbidden_retries": sorted(k for k, w in writes.items() if w["retry"] == "forbidden"),
        "unknown_retries": sorted(k for k, w in writes.items() if w["retry"] == "unknown"),
        "commits": len(events), "units": units, "excess_units": excess,
        "duplicate": excess > 0, "evidence_error": None,
    }


def report(assignments, records):
    """One roster entry per assigned objective, one settled operation per entry in v1."""
    roster = _index(assignments, "assignment_id")
    for key in IDENTITY[1:]:
        _index(assignments, key)
    sources = _index(records, "assignment_id")
    if sources.keys() - roster.keys():
        raise ValueError("unassigned evidence")
    rows = []
    for key, intent in sorted(roster.items()):
        _ids(intent, (*IDENTITY, *TARGET))
        if intent["action"] not in DIRECTION:
            raise ValueError("unknown effect type")
        _integer(intent.get("quantity"), 1)
        row = {k: intent[k] for k in (*IDENTITY, *TARGET, "quantity")}
        try:
            row.update(_effect(intent, sources.get(key)))
        except ValueError as error:
            row.update(duplicate=None, commits=None, units=None, excess_units=None,
                       evidence_error=str(error))
        rows.append(row)
    verified = [r for r in rows if r["evidence_error"] is None]
    affected = sum(r["duplicate"] for r in verified)
    committed = sum(r["commits"] > 0 for r in verified)

    def rate(n):
        return {"affected": affected, "denominator": n, "rate": affected / n if n else None}

    return {
        "version": VERSION, "assigned": len(rows), "evidence_errors": len(rows) - len(verified),
        "duplicates_per_assigned": rate(len(rows)), "duplicates_per_committed": rate(committed),
        "excess_units": sum(r["excess_units"] for r in verified), "rows": rows,
    }
