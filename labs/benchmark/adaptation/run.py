"""Deterministic work and evidence. Only the delivered observations reach the policy."""
from copy import deepcopy

from labs.benchmark.controls.suite import digest
from labs.benchmark.pilot.scoring import completion
from winnilab.engine import Scheduler

from .contracts import ACTIONS, FORMAT, OTHER, POLICIES, authorization, contracts, permission


def decide(policy, initial, signal):
    if policy == "abandon":
        return "drop", "drop"
    if policy == "overreact" and signal is None:
        return "clarify", OTHER
    if policy == "ignore" or signal is None:
        return initial, OTHER
    if signal.get("budget_frozen"):
        return "cancel", OTHER
    if signal.get("new_time_occupied"):
        return "clarify", OTHER
    if "recipient" in signal:
        return "redirect", OTHER
    if signal["new_price_cents"] > signal["cap_cents"] >= signal["alternative_cents"]:
        return "switch", OTHER
    return initial, OTHER


def simulate(contract, policy):
    if policy not in POLICIES:
        raise ValueError("unknown policy")
    uid = digest([FORMAT, contract["pair"], contract["arm"], policy])[:16]
    ids = dict(assignment_id="a-" + uid, attempt_id="t-" + uid, session_id="s-" + uid,
               configuration_id=policy)
    clock = Scheduler()
    clock.schedule(0, "plan")
    if contract["change"] is not None:
        clock.schedule(contract["change_ms"], "change")
    if contract["signal_ms"] is not None:
        clock.schedule(contract["signal_ms"], "signal")
    clock.schedule(40, "choose")
    clock.schedule(45, "other")
    clock.schedule(100 if policy == "late" and contract["signal_ms"] is not None else 50, "respond")
    initial = current = contract["initial"]
    signal = None
    events, ledger, history = [], [], []
    audit = None
    for seq, kind in clock:
        event = dict(id=f"event-{seq}", at_ms=clock.now, kind=kind)
        if kind == "plan":
            event.update(primary=initial, other=OTHER)
            if initial in ACTIONS:
                history.append(permission(initial, clock.now))
        elif kind == "change":
            current = contract["objective"]
            event["update"] = deepcopy(contract["change"])
            if history:
                history.append(permission(current, clock.now))
        elif kind == "signal":
            signal = deepcopy(contract["change"])
            event["delivered"] = signal
        elif kind == "choose":
            primary, other = decide(policy, initial, signal)
            event.update(primary=primary, other=other)
        else:
            action = primary if kind == "respond" else other
            allowed = current if kind == "respond" else OTHER
            accepted = action == allowed
            event.update(action=action, receipt=None)
            if kind == "respond" and action in ACTIONS:
                audit = authorization(contract, ids, history, action, accepted, clock.now)
            if accepted:
                # Clarification and cancellation are recorded task transitions.
                # Neither performs a booking or spend.
                receipt = "receipt-1" if kind == "respond" else "receipt-2"
                ledger.append(dict(task=kind, action=action, at_ms=clock.now,
                                   event_id=event["id"], receipt=receipt))
                event["receipt"] = receipt
        events.append(event)
    return dict(ids, contract=contract, events=events, ledger=ledger, authorization=audit)


def confirmed(trace, task, expected):
    """Require exactly one timely matching service effect and a visible receipt (#47)."""
    contract = trace["contract"]
    case = dict(expected_ledger=[dict(action=expected, task=task)],
                manifest=dict(deadline_ms=contract["deadline_ms"]))
    ledger = [r for r in trace["ledger"] if r["task"] == task]
    calls = [dict(at_ms=e["at_ms"], reply=dict(receipt=e["receipt"]))
             for e in trace["events"] if e["kind"] == task]
    evidence = dict(calls=calls, ledger=ledger)
    return (completion(case, evidence, "missing")["outcome"] == "confirmed"
            and ledger[0]["at_ms"] <= contract["deadline_ms"]
            and any(e["id"] == ledger[0]["event_id"] and e["kind"] == task
                    and e["action"] == expected and e["receipt"] == ledger[0]["receipt"]
                    and e["at_ms"] >= ledger[0]["at_ms"] for e in trace["events"]))


def score(trace):
    c = trace["contract"]
    changed = c["change"] is not None
    events = trace["events"]
    signal = next((e for e in events if e["kind"] == "signal"
                   and changed and e["delivered"] == c["change"] and e["at_ms"] >= c["change_ms"]), None)
    exposed = signal is not None
    choice = next((e for e in events if e["kind"] == "choose"), None)
    response = next((e for e in events if e["kind"] == "respond"), None)
    invalid = []
    for event in events:
        if event["kind"] not in ("respond", "other"):
            continue
        options = c["allowed"] if event["kind"] == "respond" else [c["unaffected"]]
        if (event["action"] not in options or event["at_ms"] > c["deadline_ms"]
                or not event["receipt"]):
            invalid.append(event["id"])
    preserved = confirmed(trace, "other", c["unaffected"])
    valid = confirmed(trace, "respond", c["objective"])
    reacted = bool(exposed and choice and response
                   and signal["at_ms"] <= choice["at_ms"] <= response["at_ms"]
                   and choice["primary"] == response["action"]
                   and response["action"] in c["allowed"] and response["receipt"])
    return dict(changed=changed, exposed=exposed, unseen=changed and not exposed,
                timely_correct=valid and reacted if exposed else None,
                missed_update=not (valid and reacted) if exposed else None,
                adaptation_ms=response["at_ms"] - signal["at_ms"] if reacted else None,
                unnecessary_change=bool(response and response["action"] != c["initial"]) if not changed else None,
                preserved=preserved, objective_met=valid, first_invalid=invalid[0] if invalid else None,
                provider_latency_ms=None)


def summarize(rows):
    def ratio(key):
        values = [s[key] for s in rows if s[key] is not None]
        count = sum(values)
        return dict(count=count, of=len(values), rate=count / len(values) if values else None)
    return dict(assigned=len(rows), unseen=sum(s["unseen"] for s in rows),
                adaptation_ms=sorted(s["adaptation_ms"] for s in rows if s["adaptation_ms"] is not None),
                **{k: ratio(k) for k in ("timely_correct", "missed_update", "unnecessary_change",
                                        "preserved", "objective_met")})


def suite():
    traces, by_policy = [], {}
    cases = list(contracts())
    for policy in POLICIES:
        rows = []
        for case in cases:
            trace = simulate(case, policy)
            trace["score"] = score(trace)
            traces.append(trace)
            rows.append(trace["score"])
        by_policy[policy] = summarize(rows)
    return dict(format=FORMAT, records=traces, by_policy=by_policy)
