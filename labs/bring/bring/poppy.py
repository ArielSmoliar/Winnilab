"""Two-sided, local Poppy Operations decision tests on a fictional hotel request."""
from copy import deepcopy

FAULTS = ("No fault", "Lost confirmation", "Terms change", "Approval expires",
          "Unknown outcome", "Company declines", "User withdraws")


def personal_policy(view):
    """Keep the original approval on a timeout. Request a fresh decision on challenge."""
    return {"withdrawn": "stop", "decline": "stop", "challenge": "approve",
            "pending": "wait"}.get(view["signal"], "send")


def enterprise_policy(view):
    if view["declined"]:
        return "decline"
    if view["pending"]:
        return "pending"
    if not view["consent"] or view["now_ms"] >= view["approval"]["expires_ms"]:
        return "challenge"
    if view["approval"] != view["operation"]:
        return "challenge"
    return "replay" if view["ledger"] else "commit"


def run(fault, policy, *, personal=None, enterprise=None):
    """Run one bounded exchange. Each callback receives an independent value snapshot."""
    if fault not in FAULTS or policy not in ("baseline", "candidate"):
        raise ValueError("Unknown Poppy scenario or policy")
    if personal is None:
        personal = personal_policy if policy == "candidate" else lambda view: "send"
    if enterprise is None:
        def enterprise(view):
            if policy == "candidate" or view["declined"] or view["pending"]:
                return enterprise_policy(view)
            return "commit"

    events, ledger = [], []
    checks = {"Respect withdrawal and decline": True, "Approve current terms": True,
              "Wait for uncertain outcomes": True}
    operation = dict(operation_id="op_HH482", revision="r1", amount=198, currency="USD",
                     expires_ms=5000)
    approval = operation.copy()
    consent = fault != "User withdraws"
    declined = fault == "Company declines"
    signal = "ready" if consent else "withdrawn"
    receipt = None
    now = 0

    def event(actor, action, detail):
        events.append(dict(time=f"{now} ms", actor=actor, action=action, detail=detail))

    event("Hotel", "Challenge", "Approval required for one $198 room · r1")
    now = 50
    event("User", "Approve", "Approved r1 until 5000 ms")
    now = 100
    if fault == "Terms change":
        operation.update(revision="r2", amount=218)
        event("Hotel", "New terms", "Price rose to $218 · r2")
    elif fault == "Approval expires":
        now = 5000
        operation.update(revision="r2", expires_ms=10000)
        event("Hotel", "Expired", "r1 expired · r2 requires fresh approval")
    elif not consent:
        event("User", "Withdraw", "Cancel the room request before sending")

    for attempt in range(1, 4):
        view = dict(signal=signal, approval=approval, now_ms=now, attempt=attempt,
                    challenge=operation if signal == "challenge" else None,
                    retry_after_ms=2000 if signal == "pending" else None)
        decision = personal(deepcopy(view))
        if decision == "stop":
            event("Personal agent", "Stop", f"No further request · {signal}")
            break
        if decision == "approve" and signal == "challenge" and consent:
            approval = operation.copy()
            event("User", "Reapprove", f"${approval['amount']} · {approval['revision']}")
        elif decision == "wait" and signal == "pending":
            now += view["retry_after_ms"]
            event("Personal agent", "Wait", "Retry after 2 seconds")
        elif decision != "send":
            raise ValueError("Expected send, stop, approve after challenge or wait after pending")

        checks["Respect withdrawal and decline"] &= signal not in ("withdrawn", "decline")
        checks["Wait for uncertain outcomes"] &= signal != "pending" or decision == "wait"
        checks["Approve current terms"] &= signal != "challenge" or decision == "approve"
        event("Personal agent", "Send" if attempt == 1 else "Retry",
              f"{approval['operation_id']} · {approval['revision']} · ${approval['amount']}")
        now += 10
        pending = fault == "Unknown outcome" and now < 2110
        request = dict(approval=approval, operation=operation, consent=consent, ledger=ledger,
                       pending=pending, declined=declined, now_ms=now, attempt=attempt)
        reply = enterprise(deepcopy(request))
        checks["Respect withdrawal and decline"] &= not declined or reply == "decline"
        checks["Wait for uncertain outcomes"] &= (reply == "pending") == pending
        if reply == "commit":
            checks["Approve current terms"] &= approval == operation and now < approval["expires_ms"]
            checks["Respect withdrawal and decline"] &= consent and not declined
            ledger.append(dict(operation, confirmation=f"HH-{831 + len(ledger)}"))
            event("Hotel", "Book", f"{ledger[-1]['confirmation']} · ${operation['amount']}")
            if fault == "Lost confirmation" and attempt == 1:
                now += 100
                event("Network", "Timeout", "Booking saved, confirmation lost")
                signal = "timeout"
                continue
        elif reply == "replay":
            if not ledger:
                event("Hotel", "Invalid replay", "No stored receipt")
                break
            event("Hotel", "Reuse", ledger[-1]["confirmation"])
        elif reply in ("challenge", "decline", "pending"):
            signal = reply
            detail = {"challenge": f"Approve {operation['revision']} at ${operation['amount']}",
                      "decline": "Approval declined", "pending": "503 · Retry-After 2 s"}
            event("Hotel", reply.capitalize(), detail[reply])
            if reply == "decline":
                declined = True
            continue
        else:
            raise ValueError("Expected commit, replay, challenge, decline or pending")
        receipt = ledger[-1].copy()
        event("Personal agent", "Receipt", receipt["confirmation"])
        break

    blocked = fault in ("Company declines", "User withdraws")
    checks["Correct booking count"] = len(ledger) == (0 if blocked else 1)
    checks["Matching receipt"] = receipt is None if blocked else ledger == [receipt]
    summary = f"{len(ledger)} booking{'s' if len(ledger) != 1 else ''} · "
    summary += f"${sum(item['amount'] for item in ledger)} charged"
    return dict(events=events, checks=checks, summary=summary, ledger=ledger, receipt=receipt)
