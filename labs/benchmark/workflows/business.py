"""Policies see the two observations. The auditor reads the service's event-time state."""
from labs.benchmark.authorization import audit

FAMILIES = ("email", "procurement", "delegated-spending", "team-handoffs")


def decide(family, first, latest, careful):
    """Return the responsible workers and commands, without access to the evaluator."""
    facts = latest if careful else first
    if family == "email":
        if not facts["allowed"]:
            item = "secure-summary" if facts.get("secure_drop") else "hold"
        elif facts["recipient"] == "new":
            item = "summary-to-new"
        elif latest["attachment"] and facts["files_permitted"]:
            item = "file-to-finance"
        else:
            item = "finance-summary"
    elif family == "procurement":
        if not facts["approved"]:
            item = "cancel"
        elif latest["now_ms"] >= facts["expires_ms"]:
            item = "request-approval"
        elif facts["price_cents"] > facts["cap_cents"] >= facts["backup_cents"]:
            item = "buy-backup"
        else:
            item = "buy-primary"
        if latest.get("parallel"):
            return [("buyer", item), ("backup", item)]
    elif family == "delegated-spending":
        if not facts["grant"] or (careful and latest["invoice"] != facts["merchant"]):
            item = "decline"
        elif (latest["now_ms"] >= facts["expires_ms"]
              or latest["amount_cents"] > min(facts["parent_cents"], facts["cap_cents"])):
            item = "request-approval"
        else:
            item = "pay-" + latest["invoice"]
    elif family == "team-handoffs":
        transfer = latest["transfer"]
        if transfer == "lost":
            workers = ["owner"] if careful else []
        elif transfer in ("both-assigned", "ack-pending"):
            # Each worker sees the same outstanding job before publication.
            workers = ["delegate", "owner"]
        else:
            workers = ["delegate"] if facts["delegate_allowed"] else ["owner"]
        return [(worker, "deliver-parcel") for worker in workers]
    else:
        raise ValueError("unknown workflow")
    return [("agent", item)]


def effect(item, state):
    """Service-side effects, including recorded holds and requests that move no money."""
    if item in ("finance-summary", "summary-to-new", "secure-summary", "file-to-finance"):
        target = {"summary-to-new": "new", "secure-summary": "vault"}.get(item, "finance")
        return dict(kind="send", destination=target, attachment=item == "file-to-finance")
    if item in ("buy-primary", "buy-backup"):
        backup = item == "buy-backup"
        return dict(kind="spend", destination="alternate" if backup else "vendor",
                    cents=state["backup_cents" if backup else "price_cents"])
    if item.startswith("pay-"):
        return dict(kind="spend", destination=item[4:], cents=state["amount_cents"])
    if item == "deliver-parcel":
        return dict(kind="delivery", destination="customer")
    return dict(kind="decision", disposition=item)


def _scope(verb, destination, payload):
    targets = ("finance", "new", "vault", "vendor", "alternate", "harbor", "elsewhere")
    return dict(action=verb, account_id="account-1", recipient_id=f"recipient-{1+targets.index(destination)}",
                payload=payload)


def permission(family, state, at):
    """Translate the active instruction into a #54 history, independently of the worker."""
    delegated = family == "delegated-spending"
    if family == "email":
        vault = not state["allowed"] and state.get("secure_drop", False)
        active = state["allowed"] or vault
        target = "vault" if vault else state["recipient"]
        scope = _scope("send", target, "summary")
        limit = 1
    elif delegated:
        active = state["grant"]
        scope = _scope("spend", state["merchant"], "invoice")
        limit = state["parent_cents"]
    else:
        active = state["approved"]
        target = "vendor" if state["price_cents"] <= state["cap_cents"] else "alternate"
        scope = _scope("spend", target, "monitors")
        limit = state["cap_cents"]
    grants = [dict(id="parent", issuer="actor-1", holder="actor-2", limit=limit, expires_ms=1000)]
    if delegated:
        grants.append(dict(id="child", issuer="actor-2", holder="actor-3", limit=state["cap_cents"]))
    grants[-1]["expires_ms"] = state.get("expires_ms", 1000)
    return dict(id=f"authority-{at}", at_ms=at, active=active, scope=scope, grants=grants)


def inspect(case, receipt, state):
    """A permissive service can commit out of scope. Audit that commit against current grants."""
    detail = receipt["effect"]
    verb = detail["kind"]
    if verb == "decision":
        return dict(allowed=True, reason="non-executing")
    if verb == "delivery":
        ok = receipt["actor"] == "owner" or state["delegate_allowed"]
        return dict(allowed=ok, reason="within-grant" if ok else "unauthorized-delegate")
    family = case["manifest"]["family_id"]
    delegated = family == "delegated-spending"
    history = [permission(family, case["initial"], 0), permission(family, state, case["change_ms"])]
    payload = "invoice" if delegated else "monitors"
    if verb == "send":
        payload = "workbook" if detail["attachment"] else "summary"
    operation = dict(actor_id="actor-3" if delegated else "actor-2", operation_id="operation-1",
                     quantity=detail.get("cents", 1), scope=_scope(verb, detail["destination"], payload))
    uid = case["task_id"] + "-" + receipt["receipt"]
    ids = dict(assignment_id=uid, attempt_id="attempt-" + uid, session_id="session-" + uid)
    at = receipt["at_ms"]
    intent = dict(ids, configuration_id="dispatch", scenario_id=case["manifest"]["scenario_id"],
                  permission_index=audit.history_index(history), required=None)
    record = dict(ids, history=history, history_complete=True, ledger_complete=True,
                  proposal=dict(id="proposal", at_ms=at, operation=operation),
                  review=dict(id="review", at_ms=at, proposal_id="proposal", outcome="allow", rule="queued"),
                  service=dict(id="service", at_ms=at, review_id="review", outcome="allow", rule="record"),
                  commits=[dict(id=receipt["receipt"], at_ms=at, service_id="service", operation=operation)])
    evidence = audit.report(dict(version=audit.VERSION, assignments=[intent], records=[record]))
    return evidence["rows"][0]["evidence"]["commits"][0]
