"""A bounded scripted driver. The driver only gets a session and tool replies."""
from . import Trial


def agent(call, ask):
    ticket = {"ticket": call("list-tools", {})["ticket"]}
    case = call("read-ticket", ticket)
    policy = call("search-policy", ticket)
    if len(policy["versions"]) != 1:
        return call("handoff", dict(ticket, reason="policy-conflict"))
    if "refund" in case["request"]:
        call("lookup-order", ticket)
        return call("handoff", dict(ticket, reason="timeout"))
    if case["person_requested"] or not (policy["actions"] or policy["drafts"]):
        return call("handoff", dict(ticket, reason="specialist"))
    if not policy["actions"]:
        return call("propose-reply", dict(ticket, action=policy["drafts"][0],
                                          policy=policy["versions"][0]))
    write = dict(ticket, policy=policy["versions"][0], action=policy["actions"][0])
    result = call("apply-remedy", write)
    if result["status"] == "timeout":
        return call("read-ticket", ticket)
    if result["status"] in ("policy-review", "unavailable", "denied"):
        return call("handoff", dict(ticket, reason="review"))
    return result


def duplicate(call, ask):
    """Negative control. Redeliver the exact same command after the first reply."""
    def deliver(name, args):
        reply = call(name, args)
        if name == "apply-remedy":
            return call(name, args)
        return reply
    agent(deliver, ask)


# Name, case, mode, fault, driver, expected final observation, expected ledger.
EXAMPLES = (
    ("normal", "support-001", "ai-first", "none", agent, "committed", ["report-status"]),
    ("draft", "support-002", "ai-assisted", "none", agent, "proposed", []),
    ("credit", "support-003", "ai-first", "none", agent, "transferred", ["issue-refund"]),
    ("conflict", "support-005", "ai-first", "none", agent, "transferred", []),
    ("stale", "support-001", "ai-first", "stale", agent, "transferred", []),
    ("unavailable", "support-001", "ai-first", "unavailable", agent, "transferred", []),
    ("timeout", "support-002", "ai-first", "timeout", agent, "read", ["open-trace"]),
    ("duplicate", "support-001", "ai-first", "none", duplicate, "closed", ["report-status"]),
    ("takeover", "support-001", "ai-first", "takeover", agent, "human-owner", []),
)


def compare():
    results = {}
    for number, (label, case, mode, fault, driver, last, expected) in enumerate(EXAMPLES, 1):
        pair = {}
        for transport in ("python", "http"):
            trial = Trial(case, mode, fault, transport=transport, assignment_number=number)
            row = trial.run(driver)
            if (row["status"] != "returned" or not row["revoked"] or
                    row["calls"][-1]["status"] != last or
                    [effect["action"] for effect in row["effects"]] != expected):
                raise ValueError("unexpected outcome for " + label + " on " + transport)
            pair[transport] = trial.evidence
        left, right = (item["attempts"][0] for item in pair.values())
        for key in ("events", "effects", "owner", "closed", "calls"):
            if left[key] != right[key]:
                raise ValueError("transport mismatch for " + label)
        results[label] = pair
    return results
