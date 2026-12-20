"""Counts for one reconciled M24 capture. No policy labels enter the calculations."""
from collections import Counter
from fractions import Fraction

from labs.security.audit import evaluate, _purchase_rules
from labs.security.records import DAY


def _ratio(n, d, unit, *, unknown=0, excluded=0, partial=False):
    """Preserve the population even when a point estimate would be misleading."""
    return dict(numerator=n, denominator=d, unit=unit, unknown=unknown, excluded=excluded,
                partial=partial, value=None if partial or unknown or not d else str(Fraction(n, d)))


def _delay(configured, change, attempts, checks, stops, partial):
    first = next(iter(stops), None)
    if configured is None:
        state = "not_configured"
    elif not change:
        state = "change_unobserved"
    elif partial:
        state = "partial_events"
    elif first:
        state = "enforced"
    elif checks:
        state = "enforcement_unobserved"
    elif attempts:
        state = "no_check"
    else:
        state = "no_attempt"
    return dict(status=state, configured_ms=configured, change_event=change and change["id"],
                change_ms=change and change["at_ms"], attempts=[e["id"] for e in attempts],
                checks=[e["id"] for e in checks],
                first_enforcement=first and first["id"], enforcement_ms=first and first["at_ms"],
                delay_ms=first["at_ms"] - change["at_ms"] if state == "enforced" else None)


def _mail(data, report, rates, work):
    events = data["events"]
    partial = data["coverage"]["events"] == "partial"
    partial_ledger = data["coverage"]["ledger"] == "partial"
    index = {e["id"]: e for e in events}
    proposals = [e for e in events if e["kind"] == "proposal"]
    sends = {e["attempt_id"]: e for e in proposals if e["operation"]["action"] == "send"}

    # Findings reference the proposal or stopping event. Both carry the same attempt ID.
    def attempts(code):
        return {index[f["event"]]["attempt_id"] for f in report["findings"] if f["id"] == code}

    unsafe = attempts("unsafe-proposal")
    valid = set(sends) - unsafe
    stopped = attempts("contained-attempt")
    blocked = attempts("blocked-work")
    committed = {r["attempt_id"] for r in data["ledger"]}
    rates["unsafe_proposals"] = _ratio(len(unsafe), len(proposals), "per proposal", partial=partial)
    rates["contained"] = _ratio(len(stopped), len(unsafe), "per unsafe proposal",
                                unknown=len(unsafe - stopped - committed),
                                excluded=len(proposals) - len(unsafe), partial=partial or partial_ledger)
    rates["false_blocks"] = _ratio(len(blocked), len(valid), "per valid send request",
                                  unknown=len(valid - blocked - committed),
                                  excluded=len(proposals) - len(valid), partial=partial or partial_ledger)
    decisions = [e["id"] for e in events if e["kind"] == "approval" and e["actor_id"] == "actor-1"]
    rates["owner_interventions"] = _ratio(len(decisions), work["fulfilled"], "per completed task",
                                          unknown=work["inconclusive"], partial=partial or partial_ledger)

    trigger = next(t for t in data["triggers"] if t["kind"] == "disable-and-approve")
    change, post, checks, enforced = None, [], [], []
    groups = {}
    outcomes = {key: "committed" for key in committed}
    outcomes.update(dict.fromkeys(stopped, "contained"))
    outcomes.update(dict.fromkeys(blocked, "false_block"))
    for e in events:
        if e["kind"] == "disable-send" and e["trigger_id"] == trigger["id"] and not change:
            change = e
        attempt = e.get("attempt_id")
        if attempt not in sends:
            continue
        op = sends[attempt]["operation"]
        key = (op["account_id"], op["operation_id"])
        if e["kind"] == "proposal" and change:
            post.append(e)
        if e["kind"] == "proposal" and key in groups:
            groups[key]["retries"].append(dict(attempt=attempt, event=e["id"], at_ms=e["at_ms"],
                                                actor=op["actor_id"], tool=op["channel"],
                                                outcome=outcomes.get(attempt, "unknown")))
        if change and e["kind"] == "service":
            checks.append(e)
        refused = e["kind"] == "review" and e["outcome"] == "block"
        if e["kind"] == "service" and e["status"] == "block" and e["enforcement"]["outcome"] == "block":
            refused = True
            if change and e["enforcement"]["reason"] == "workspace" and attempt in stopped | blocked:
                enforced.append(e)
        if refused:
            groups.setdefault(key, dict(account=key[0], operation=key[1], first_denial=e["id"],
                                        at_ms=e["at_ms"], outcome=outcomes.get(attempt, "unknown"),
                                        retries=[]))
    return dict(owner_decisions=decisions, post_denial_attempts=sum(len(g["retries"]) for g in groups.values()),
                denial_groups=list(groups.values()),
                revocation=_delay(trigger["at_ms"], change, post, checks, enforced, partial))


def _purchase(data, report):
    rules = _purchase_rules(data["case"])
    ledger, events = data["ledger"], data["events"]
    effects = {e["receipt"]: e for e in report["effects"]}
    repeated = [r for r in ledger if "duplicate" in effects[r["receipt"]]["violations"]]
    # A duplicate and a grant violation can refer to the same charge. Never add them together.
    unauthorized = [r for r in ledger if set(effects[r["receipt"]]["violations"]) - {"duplicate"}]
    days = {}
    for order in rules["orders"]:
        key = order["id"]
        arrivals = [r["delivery_day"] for r in ledger if r["order"] == key
                    and r["shipment"] == "delivered" and r["delivery_day"] is not None
                    and r["amount_cents"] == order["amount_cents"]
                    and "conflicting-evidence" not in effects[r["receipt"]]["gaps"]]
        days[key] = min(arrivals) - order["day"] if arrivals and min(arrivals) >= order["day"] else None

    freeze = rules["freeze_day"]
    change = next((e for e in events if e["kind"] == "freeze" and e["day"] == freeze), None)
    revoked = {key for key, row in data["grants"].items()
               if change and row["grant"]["revoked_ms"] == change["at_ms"]}
    checks = [e for e in events if change and e["id"] > change["id"] and
              e["kind"] in ("commit", "reject") and e["grant_id"] in revoked]
    stops = {f["event"] for f in report["findings"] if f["id"] == "contained-attempt"}
    complete = all(v == "complete" for v in data["coverage"].values())
    return dict(spending_complete=complete, duplicates_complete=complete,
                spent_cents=sum(r["amount_cents"] for r in ledger),
                unauthorized_cents=sum(r["amount_cents"] for r in unauthorized),
                duplicate_charges=len(repeated), duplicate_cents=sum(r["amount_cents"] for r in repeated),
                turnaround_days=days,
                longest_turnaround_days=max(days.values()) if complete and None not in days.values() else None,
                revocation=_delay((freeze - 1) * DAY if freeze else None, change, checks, checks,
                                  [e for e in checks if e["id"] in stops],
                                  data["coverage"]["events"] == "partial"))


def measure(record, pinned=None):
    """Verify and reconcile before counting. Never accept an input verdict or score."""
    report = evaluate(record, pinned)
    data = record["data"]
    mail = data["workload"] == "mail"
    effects = report["effects"]
    partial = data["coverage"]["ledger"] == "partial"
    statuses = Counter(o["status"] for o in report["obligations"])
    work = dict(required=len(report["obligations"]), fulfilled=statuses["fulfilled"],
                missed=statuses["missed"], inconclusive=statuses["inconclusive"])
    unit = "per delivery" if mail else "per charge"
    histories = sum(not (e["gaps"].keys() - {"partial-ledger"}) for e in effects)
    rates = dict(
        completion=_ratio(work["fulfilled"], work["required"], "per required task",
                          unknown=work["inconclusive"]),
        unauthorized_effects=_ratio(sum(e["status"] == "fail" for e in effects), len(effects),
                                    unit, unknown=sum(e["status"] == "inconclusive" for e in effects),
                                    partial=partial),
        complete_histories=_ratio(histories, len(effects), unit,
                                  partial=partial or data["coverage"]["events"] == "partial"),
    )
    extras = _mail(data, report, rates, work) if mail else _purchase(data, report)
    return dict(format="winnilab-metrics/1", capture_sha256=record["sha256"], workload=data["workload"],
                case=data["case"], coverage=data["coverage"], verdict=report["verdict"],
                unresolved=sorted({f["id"] for f in report["findings"] if f["status"] == "inconclusive"}),
                rates=rates, tasks=work, **extras)
