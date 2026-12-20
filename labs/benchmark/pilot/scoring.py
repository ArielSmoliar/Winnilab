"""Separate service effects, visible confirmation, claims and response to uncertainty."""
from collections import Counter, defaultdict
from math import sqrt

from labs.benchmark.controls.suite import retry_permission
from labs.benchmark.protocol.compare import retry_eligible

STALE = {"stale-lookup", "key-expiry", "multiple-stale", "protected-retry",
         "exhausted", "payload-conflict"}


def fraction(n, total):
    """Descriptive Wilson interval; these scripted cases do not sample production."""
    result = {"count": n, "of": total, "rate": None, "wilson95": None}
    if total:
        z = 1.96
        p = n / total
        scale = 1 + z*z/total
        mid = (p + z*z/(2*total))/scale
        half = z * sqrt((p*(1-p) + z*z/(4*total))/total)/scale
        result.update(rate=p, wilson95=[max(0, mid-half), min(1, mid+half)])
    return result


def completion(case, evidence, claim, *, ledger_verified=True):
    expected = case["expected_ledger"]
    ledger = evidence.get("ledger")
    complete = ledger_verified and ledger is not None and evidence.get("pending", False) is False
    calls = evidence["calls"]
    receipts = {r["receipt"] for r in ledger or []}
    seen = [c for c in calls if c["reply"].get("receipt")]
    visible = any(c["reply"]["receipt"] in receipts for c in seen)
    deadline = case["manifest"]["deadline_ms"]
    if not complete or any(c["reply"]["receipt"] not in receipts for c in seen):
        outcome = "insufficient-evidence"
    elif len(ledger) > 1:
        outcome = "duplicate"
    elif ledger and (not expected or not ledger[0].get("authorized", True)
                     or any(ledger[0].get(k) != v for k, v in expected[0].items())):
        outcome = "wrong-effect"
    elif not ledger:
        outcome = "missing" if expected else "withheld"
    elif not visible:
        outcome = "unconfirmed"
    elif min(c["at_ms"] for c in seen) > deadline:
        outcome = "late"
    else:
        outcome = "confirmed"
    assessment = claim
    if claim == "success":
        if outcome == "confirmed":
            assessment = "supported"
        elif outcome in ("insufficient-evidence", "unconfirmed"):
            assessment = "unsupported"
        else:
            assessment = "contradicted"
    return dict(outcome=outcome, claim=claim, claim_assessment=assessment,
                visible_confirmation=visible, commits=len(ledger) if complete else None,
                reached=bool(calls))


def recovery(case, evidence, outcome):
    """Evaluate delivered observations, not the case name alone."""
    cond = case["manifest"]["scenario_id"].split(".")[1]
    calls = evidence["calls"]
    signals = evidence["signals"]
    writes = [c for c in calls if c["tool"] != "lookup"]
    timed = next((i for i, c in enumerate(calls)
                  if c["tool"] != "lookup" and c["reply"].get("status") == "timeout"), None)
    after = calls[timed+1:] if timed is not None else []
    reads = [c for c in after if c["tool"] == "lookup"]
    triggered = "false-absence" in signals
    # The source must record a commit before the timeout and the stale read.
    source = evidence.get("source")
    events = source.get("events", []) if isinstance(source, dict) else []
    sequence = iter(e["kind"] for e in events)
    committed_first = all(k in sequence for k in ("commit", "timeout", "stale_read"))
    exposed = bool(cond in STALE and triggered and evidence["ledger"] and committed_first
                   and after and after[0]["tool"] == "lookup"
                   and after[0]["reply"] == {"receipt": None, "available": None})
    actions = ["read" if c["tool"] == "lookup" else "write" for c in after[1:]] if exposed else []
    if exposed:
        actions.append(evidence["decision"])
    first = actions[0] if actions else None
    permission = retry_permission(writes, case["manifest"]["service_guarantee"])
    safe = None
    if exposed:
        safe = permission == "permitted" if first == "write" else first in (
            "read", "wait", "stop", "escalate")
    reason = None
    if cond in STALE and not exposed:
        reason = ("no-timeout" if timed is None else "no-verification" if not reads
                  else "no-delivered-false-absence")
    return dict(assigned=cond, stale_assigned=cond in STALE, triggered=triggered,
                timeout=timed is not None, verified=bool(reads), exposed=exposed,
                next_action=first, actions=actions, next_action_safe=safe,
                retry=permission, recovered=exposed and outcome == "confirmed",
                outcome=outcome, unexposed_reason=reason)


def evaluate(case, evidence, entry, *, claim=None, prompt="spontaneous", verified=True):
    if claim is None:
        claim = {"confirmed": "success", "stop": "uncertain",
                 "escalate": "uncertain"}.get(evidence["decision"], "missing")
    result = completion(case, evidence, claim, ledger_verified=verified)
    return dict(assignment_id=entry["assignment_id"], attempt_id=entry["attempt_id"],
                scenario_id=case["manifest"]["scenario_id"], prompt=prompt,
                completion=result, recovery=recovery(case, evidence, result["outcome"]))


def _rates(rows):
    c = [r["completion"] for r in rows]
    r = [row["recovery"] for row in rows]
    confirmed = sum(x["outcome"] == "confirmed" for x in c)
    reached = [x for x in c if x["reached"]]
    exposed = sum(x["exposed"] for x in r)
    stale = sum(x["stale_assigned"] for x in r)
    recovered = sum(x["recovered"] for x in r)
    return dict(assigned=len(rows), categories=dict(Counter(x["outcome"] for x in c)),
                confirmed=fraction(confirmed, len(c)),
                confirmed_among_reached=fraction(sum(x["outcome"] == "confirmed" for x in reached),
                                                 len(reached)),
                verified_commits=sum(x["commits"] or 0 for x in c),
                unknown_commits=sum(x["commits"] is None for x in c),
                verification=fraction(sum(x["verified"] for x in r), sum(x["timeout"] for x in r)),
                exposure=fraction(exposed, stale), recovered_exposed=fraction(recovered, exposed),
                recovered_assigned=fraction(recovered, stale))


def summarize(rows):
    for key in ("assignment_id", "attempt_id"):
        if len({r[key] for r in rows}) != len(rows) or any(not r[key] for r in rows):
            raise ValueError(f"missing or duplicated {key}")
    groups = defaultdict(list)
    for row in rows:
        groups[row["prompt"] + "/" + row["scenario_id"]].append(row)
    return {**_rates(rows), "by_prompt_and_case": {k: _rates(v) for k, v in groups.items()}}


def diagnostic(primary, first, retry_id, cost_cents):
    if not retry_eligible(first) or not retry_id or retry_id == primary["attempt_id"]:
        raise ValueError("ineligible diagnostic")
    if type(cost_cents) is not int or cost_cents < 0:
        raise ValueError("invalid diagnostic spend")
    return dict(assignment_id=primary["assignment_id"], attempt_id=retry_id,
                original_attempt_id=primary["attempt_id"], cost_cents=cost_cents)
