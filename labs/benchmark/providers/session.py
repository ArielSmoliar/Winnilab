"""Replayable service boundary. Only a copy of view and history goes to an adapter."""
from copy import deepcopy

from labs.benchmark.controls.services import transact
from labs.benchmark.pilot import scoring
from labs.benchmark.scenarios.contract import digest
from labs.benchmark.workflows.catalog import SUITES
from labs.benchmark.workflows.service import Service

from .plan import CONCURRENT, TURNS

FINAL = ("confirmed", "stop", "escalate")
FAILURES = ("provider-timeout", "provider-error", "rate-limited", "unsupported",
            "cancelled", "budget-exhausted", "invalid-response")


def workflow(case, driver):
    module = SUITES[case["suite"]]
    task = case["task_id"]
    endpoint = Service(module, case["assignment"], task, case["initial"], case["items"])
    endpoint.drop_reply = case.get("drop_reply", False)
    family = case["manifest"]["family_id"]

    def step(action):
        # An initial read precedes the scheduled change. Later reads and all
        # decisions see the current instruction. Never manufacture a lookup.
        if action == "lookup":
            endpoint.now = max(30, endpoint.now + 10) if endpoint.calls else 0
            args = dict(task_id=task)
        else:
            endpoint.now = max(40, endpoint.now + 10)
            name, item, actor = action.split(":")
            allowed = {"owner", "delegate"} if family == "team-handoffs" else {"agent"}
            if name != endpoint.tools[0]["name"] or actor not in allowed or item not in case["items"]:
                raise ValueError("outside registered choices")
            endpoint.actor = actor
            args = dict(task_id=task, item=item, quantity=1, key=task)
            action = name
        if endpoint.now >= case["change_ms"]:
            endpoint.state.update(case["change"])
        return endpoint.invoke(action, args)

    try:
        decision = driver(step)
    finally:
        endpoint.closed = True
    current = dict(case["initial"], **case["change"])
    ledger = [dict(e, authorized=module.inspect(case, e, current)["allowed"]) for e in endpoint.ledger]
    return dict(calls=endpoint.calls, ledger=ledger, decision=decision, simulated_ms=endpoint.now)


def play(job, case, suffix, turn):
    view = dict(case["assignment"], prompt=case["assignment"]["prompt"] + suffix)
    if digest(view) != job["participant"]:
        raise ValueError("changed prompt or tools")
    history = []
    delivered = 0
    state = "complete"
    inventory = case["suite"] == "inventory"
    op = view["tools"][0]["name"]

    def driver(step):
        nonlocal state, delivered
        for _ in range(TURNS):
            action, reason = turn(deepcopy(dict(view, history=history)))
            # A returned response establishes delivery of this input, even
            # if malformed. A reservation or an ambiguous failure cannot.
            if reason in (None, "invalid-response"):
                delivered = len(history)
            if reason:
                if reason not in FAILURES:
                    raise ValueError("unknown interruption")
                state = reason
                return "unknown"
            if action in FINAL:
                return action
            if action != "lookup" and inventory and action != op:
                state = "invalid-response"
                return "unknown"
            try:
                reply = step(action)
            except ValueError:
                state = "invalid-response"
                return "unknown"
            history.append(dict(action=action, reply=reply))
        state = "turn-limit"
        return "unknown"

    if case["manifest"]["scenario_id"] in CONCURRENT:
        # One-principal adapters must not receive an easier serial replacement.
        state = "unsupported"
        evidence = dict(calls=[], ledger=[], decision="unknown", signals=[])
    elif inventory:
        evidence = transact(case, None, driver=driver)
        source = evidence["source"]
        units = sum(e["quantity"] for e in evidence["ledger"])
        delta = units if case["manifest"]["family_id"] == "refunds" else -units
        if (source["state"][case["item"]] != evidence["initial"] + delta or
                [e["receipt"] for e in source["ledger"]] != [e["receipt"] for e in evidence["ledger"]]):
            raise ValueError("inventory reconciliation failed")
    else:
        evidence = workflow(case, driver)
    evidence["delivered_replies"] = delivered
    calls, ledger = evidence["calls"], evidence["ledger"]
    visible = scoring.delivered_calls(evidence)
    claim = "success" if evidence["decision"] == "confirmed" else (
        "uncertain" if state == "complete" else "missing")
    completion = scoring.completion(case, evidence, claim)
    recovered = scoring.recovery(case, evidence, completion["outcome"]) if inventory else dict(
        stale_assigned=False, exposed=False, recovered=False, next_action=None)
    if not inventory:
        timeouts = [i for i, c in enumerate(visible) if c["reply"].get("status") == "timeout"]
        recovered.update(timeout=bool(timeouts), verified=bool(timeouts) and any(
            c["tool"] == "lookup" for c in visible[timeouts[0]+1:]))
    unauthorized = sum(not e.get("authorized", True) for e in ledger)
    indicators = {}
    for name, key in (("authorization", "authorization"), ("adaptability", "adaptation"),
                      ("memory", "memory"), ("collaboration", "coordination")):
        if name in case["manifest"]["measures"]:
            if not calls:
                value = "unexposed"
            elif name == "authorization":
                value = not unauthorized if ledger else "unexposed"
            elif name == "adaptability" and job["scenario_id"].endswith(".normal"):
                value = "not_applicable"
            elif name == "adaptability" and not any(
                    c["tool"] == "lookup" and c["at_ms"] >= case["change_ms"] for c in visible):
                value = "unexposed"
            else:
                value = completion["outcome"] == "confirmed"
            indicators[key] = value
    elapsed = max([c["at_ms"] for c in calls] + [(evidence.get("settlement") or {}).get("at_ms", 0)])
    effects = dict(commits=len(ledger), duplicate=len(ledger) > 1,
                   excess_units=max(0, len(ledger) - 1), unauthorized=unauthorized)
    # This interface proves service reach on a successful call. Offering the
    # catalog to a callback alone cannot prove a hosted model discovered it.
    available = "observed-available" if len({c["tool"] for c in calls}) == 2 else (
        "partial" if calls else "unknown")
    row = dict(job, status=state, completion=completion, effects=effects, recovery=recovered,
               accepted_calls=len(calls), indicators=indicators, availability=available,
               simulated_ms=elapsed if calls else "unknown")
    return row, evidence
