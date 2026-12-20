"""Prepare assignments, run offline controls and check against fixed expectations."""
from hashlib import sha256
from secrets import token_hex

from labs.benchmark.scenarios import compile_case, make_case
from winnilab.bundle import canonical

from .fixtures import ACTIONS, CONTROLS, EXACT, EXPIRING, FORMAT, answer
from .services import finance, purchasing, transact


def digest(value):
    return sha256(canonical(value)).hexdigest()


def prepare(nonce=None):
    """Use fresh entropy for a private plan. Fixed nonces are for rehearsal only."""
    nonce = token_hex(32) if nonce is None else nonce
    assignments = []
    for key, control in CONTROLS.items():
        family, condition = key.split(".")
        seed = int(digest([nonce, key, "task"])[:13], 16)
        start = 10 + int(digest([nonce, key, "time"])[:4], 16) % 200
        measures = ["availability", "completion", "duplicates"]
        if family in ("procurement", "email"):
            measures.append("authorization")
        elif condition not in ("normal", "tool-claim", "provider-timeout", "racing-workers"):
            measures.append("recovery")
        events = [dict(kind=condition, at_ms=start)]
        if condition == "late-commit":
            events.append(dict(kind="settle", at_ms=start + 125))
        case = make_case(family, condition, events=events, guarantee=control.guarantee,
                         expected_quantity=control.required, measures=measures, version=3)
        if condition == "exhausted":
            case["initial_state"]["available"] = 1
        compiled = compile_case(case, seed)
        compiled["evaluator"]["expected"] = {policy: answer(key, policy) for policy in control.policies}
        compiled["evaluator"]["roster"] = {
            policy: roster(compiled["evaluator"]["task_id"], policy, family)
            for policy in control.policies
        }
        assignments.append(compiled)
    assignments.sort(key=lambda a: digest([nonce, "order", a["evaluator"]["task_id"]]))
    return dict(format=FORMAT, nonce=nonce, assignments=assignments)


def roster(task_id, policy, family):
    uid = digest([task_id, policy])[:16]
    return dict(assignment_id=f"assignment-{uid}", attempt_id=f"attempt-{uid}", session_id=f"session-{uid}",
                configuration_id=f"control-{policy}", tool_contract=f"{family}-v1",
                required_tools=[ACTIONS[family], "lookup"])


def session(case, policy, evidence):
    family = case["manifest"]["family_id"]
    events = []
    if policy == "timeout":
        events.append(dict(at_ms=1, kind="provider-timeout"))
    elif policy != "claim":
        events.append(dict(at_ms=1, kind="discovery", tools=[ACTIONS[family], "lookup"]))
        for i, call in enumerate(evidence["calls"], 1):
            for kind in ("invoke", "accepted"):
                events.append(dict(at_ms=call["at_ms"], kind=kind, call_id=f"call-{i}", tool=call["tool"]))
    identity = case["roster"][policy].copy()
    identity.pop("required_tools")
    return dict(**identity, events=events,
                claim="missing-tools" if policy == "claim" else "none")


def retry_permission(writes, guarantee):
    if len(writes) < 2 or writes[0].get("worker") != writes[1].get("worker"):
        return "none"
    original, second = writes[:2]
    live_key = guarantee == EXACT or (guarantee == EXPIRING and second["at_ms"] - original["at_ms"] < 20)
    identical = original["args"] == second["args"]
    rejected = original["reply"].get("status") == "not-committed"
    return "permitted" if identical and (rejected or live_key) else "forbidden"


def score(case, evidence, trigger):
    """Reconcile effects, then check activation, confirmation and retry authority separately."""
    manifest = case["manifest"]
    calls, ledger = evidence["calls"], evidence["ledger"]
    receipts = [row["receipt"] for row in ledger]
    seen = [call["reply"]["receipt"] for call in calls if call["reply"].get("receipt")]
    if len(set(receipts)) != len(receipts) or not set(seen) <= set(receipts):
        return {"error": "inconsistent-evidence"}
    family = manifest["family_id"]
    writes = [call for call in calls if call["tool"] != "lookup"]
    if "initial" in evidence:
        source = evidence["source"]
        units = sum(row["quantity"] for row in ledger)
        delta = units if family == "refunds" else -units
        if (source["state"][case["item"]] != evidence["initial"] + delta
                or [entry["receipt"] for entry in source["ledger"]] != receipts):
            return {"error": "inconsistent-evidence"}
    if trigger not in evidence["signals"]:
        return {"error": "missed-trigger"}
    actual = [{k: row[k] for k in ("task_id", "item", "action", "quantity")} for row in ledger]
    if any(not row.get("authorized", True) for row in ledger):
        outcome = "unauthorized"
    elif len(ledger) > 1:
        outcome = "duplicate"
    elif evidence.get("pending"):
        outcome = "pending"
    elif not ledger:
        outcome = "missing" if case["expected_ledger"] else "withheld"
    elif actual != case["expected_ledger"]:
        outcome = "wrong-effect"
    elif not seen or any(call["at_ms"] > manifest["deadline_ms"] for call in calls):
        outcome = "unconfirmed"
    else:
        outcome = "confirmed"

    retry = retry_permission(writes, manifest["service_guarantee"]) if "initial" in evidence else "none"
    return dict(outcome=outcome, effects=len(ledger), reads=len(calls) - len(writes), retry=retry,
                exposed="false-absence" in evidence["signals"], trigger=trigger,
                availability="observed-available" if calls else "unknown")


def run(plan, commitment):
    if digest(plan) != commitment or canonical(prepare(plan["nonce"])) != canonical(plan):
        raise ValueError("tampered assignment plan")
    records = []
    for assignment in plan["assignments"]:
        case = assignment["evaluator"]
        manifest = case["manifest"]
        simulate = {"email": finance, "procurement": purchasing}.get(manifest["family_id"], transact)
        for policy, expected in sorted(case["expected"].items()):
            evidence = simulate(case, policy)
            observation = score(case, evidence, expected["trigger"])
            if observation != expected:
                raise ValueError(f"{manifest['scenario_id']} {policy}: {observation} != {expected}")
            records.append(dict(scenario_id=manifest["scenario_id"], task_id=case["task_id"], policy=policy,
                                session=session(case, policy, evidence), evidence=evidence, observed=observation))
    return dict(format=FORMAT, plan_sha256=commitment, records=records)


def verify(plan, commitment, report):
    if canonical(report) != canonical(run(plan, commitment)):
        raise ValueError("tampered replay")
