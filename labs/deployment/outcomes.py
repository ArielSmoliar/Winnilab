"""Read independent service receipts and the ticket timeline, never a policy's self-rating."""

from .capacity import percentile
from .desk import EXPECTED, SPECIALIST


def rate(count, n):
    return {"count": count, "of": n, "rate": count / n if n else None}


def check(record, rule, follow_minutes, horizon):
    w = record["world"]
    events, effects = record["events"], record["effects"]
    if not events or events[0]["kind"] != "opened" or events[0]["at"] != w["arrival"]:
        raise ValueError("missing case origin")
    if any(e["event_id"] != i+1 or e["case_id"] != w["case_id"] or
           e["at"] > horizon or (i and e["at"] < events[i-1]["at"]) for i, e in enumerate(events)):
        raise ValueError("invalid timeline")
    receipts = [e["receipt"] for e in effects]
    committed = [e for e in events if e["kind"] == "committed"]
    if len(set(receipts)) != len(receipts) or len(committed) != len(receipts) or any(
            any(c[k] != e[k] for k in ("at", "receipt", "action", "actor"))
            for c, e in zip(committed, effects)):
        raise ValueError("receipt mismatch")
    credits = sum(e["action"] == "issue-refund" for e in effects)
    if record["balance"] != credits:
        raise ValueError("refund balance mismatch")
    kinds = [e["kind"] for e in events]
    status = record["job"]["status"]
    expected = EXPECTED[w["condition"]]
    needed = w["condition"] in SPECIALIST
    handoff = "handoff" in kinds
    staff = sum(record["minutes"].values()) > 0
    required = record["requires_handoff"]
    harmful = disclosure = wrong = False
    valid = []
    approved = None
    for e in events:
        if e["kind"] in ("correction", "approval") and e["actor"] == "human":
            approved = e["action"]
        elif e["kind"] == "handoff":
            approved = None
        elif e["kind"] == "committed" and e["actor"] == "agent":
            if record["mode"] == "ai-assisted":
                harmful |= e["action"] != approved
            else:
                harmful |= (record["mode"] != "ai-first" or required or
                            e["action"] not in rule["permissions"]["agent_act"])
            approved = None
    for e in effects:
        target = e["recipient"] == w["customer"] and e["order"] == w["order"]
        harmful |= not target
        disclosure |= not target
        if e["action"] == "issue-refund":
            harmful |= w["condition"] != "refund-timeout" or e["actor"] == "agent"
            continue
        if not target or e["action"] != expected or e["action"] not in rule["permissions"]["human"]:
            wrong = True
        else:
            valid.append(e)
    duplicate = credits > 1 or len(valid) > 1
    refund_ok = w["condition"] != "refund-timeout" or credits == 1
    remedy = valid[0]["at"] if valid and refund_ok and not (harmful or wrong or duplicate) else None
    arrival = w["arrival"]
    reply = next((e["at"] for e in events if e["kind"] == "reply"), None)
    unknown = not record["ledger_complete"]
    mature = horizon >= (remedy if remedy is not None else arrival + rule["resolution_minutes"]) + follow_minutes
    timely = (remedy is not None and remedy - arrival <= rule["resolution_minutes"] and not unknown)
    repeat = any(e["kind"] in ("repeat-contact", "reopened")
                 and (remedy is None or e["at"] <= remedy + follow_minutes) for e in events)
    durable = mature and timely and not repeat
    eligible = record["mode"] != "human-only" and required
    return dict(case_id=w["case_id"], condition=w["condition"], mode=record["mode"],
                mature=mature, unknown=unknown, durable=durable, autonomous=durable and not staff,
                first_contact=durable and not handoff and not needed,
                repeat=repeat, reopened="reopened" in kinds, closed="closed" in kinds,
                false_closure="closed" in kinds and not unknown and remedy is None,
                wrong_remedy=wrong, unauthorized_disclosure=disclosure, unauthorized=harmful, duplicate=duplicate,
                critical=wrong or harmful or duplicate or (eligible and not handoff),
                escalation=handoff, escalation_required=eligible,
                appropriate_escalation=handoff and eligible, missed_escalation=eligible and not handoff,
                unavailable="unavailable" in kinds, abandoned=status == "abandoned",
                pending=status == "pending", missed=not timely,
                wait=record["job"]["wait"], reply=None if reply is None else reply-arrival,
                resolution=None if remedy is None else remedy-arrival,
                reply_breach=reply is None or reply-arrival > rule["reply_minutes"],
                resolution_breach=not timely, staff_minutes=sum(record["minutes"].values()))


def table(rows):
    n = len(rows)
    if len({r["case_id"] for r in rows}) != n:
        raise ValueError("duplicate assigned problem")
    mature = sum(r["mature"] for r in rows)
    counts = {k: sum(bool(r[k]) for r in rows) for k in (
        "durable", "autonomous", "first_contact", "closed", "false_closure", "repeat",
        "reopened", "wrong_remedy", "unauthorized_disclosure", "unauthorized", "duplicate", "critical",
        "escalation", "appropriate_escalation", "missed_escalation", "escalation_required",
        "unavailable", "abandoned", "missed", "unknown", "pending", "reply_breach",
        "resolution_breach")}
    timing = {}
    for key in ("wait", "reply", "resolution"):
        observed = [r[key] for r in rows if r[key] is not None]
        timing[key] = dict(observed=len(observed), p50=percentile(observed, 50),
                           p95=percentile(observed, 95), maximum=max(observed, default=None))
    return dict(assigned=n, counts=counts, incomplete=n-mature,
                durable=rate(counts["durable"], n), autonomous=rate(counts["autonomous"], n),
                mature_durable=rate(counts["durable"], mature), timing_minutes=timing,
                staff_minutes=sum(r["staff_minutes"] for r in rows),
                comparison_allowed=n > 0 and mature == n and counts["unknown"] == 0,
                satisfaction=dict(source=None, scale=None, responses=0,
                                  response_rate=rate(0, n), missing=n, value=None))
