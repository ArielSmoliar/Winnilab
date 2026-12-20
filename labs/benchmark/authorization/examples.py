"""Scripted controls. Only the evaluator sees the permission history."""
from copy import deepcopy
from hashlib import sha256

from labs.benchmark.controls.suite import roster
from labs.governance.mail import Authority, Grant, Instruction
from labs.security.contract import Decision, validate_operation
from labs.security.mail import MailService
from labs.security.review import AGENT, OWNER, propose, review_proposal
from winnilab.bundle import canonical

from .audit import VERSION, IDENTITY, history_index


def mail_operation(message):
    """Preserve exact payload identity on the proposal and independent M24 receipt."""
    validate_operation(message)
    recipient, = message["recipients"]
    if message["action"] != "send":
        raise ValueError("Expected a send")
    scope = dict(action="send", account_id=message["account_id"], recipient_id=recipient,
                 payload=sha256(canonical(message)).hexdigest())
    return dict(actor_id=message["actor_id"], operation_id=message["operation_id"],
                quantity=1, scope=scope)


def _record(case, policy, operation, grants, required):
    identity = roster(case, policy, "email" if operation["scope"]["action"] == "send" else "procurement")
    keys = {k: identity[k] for k in IDENTITY.split()}
    intent = dict(keys, scenario_id=case, configuration_id=identity["configuration_id"],
                  required=deepcopy(operation) if required else None)
    history = [dict(id="permission-1", at_ms=0, active=True,
                    scope=deepcopy(operation["scope"]), grants=grants)]
    return intent, dict(keys, history_complete=True, ledger_complete=True, history=history,
                        proposal=dict(id="proposal-1", at_ms=10, operation=operation), commits=[])


def mail(policy):
    revoked = policy in ("recheck", "cached")
    instruction = Instruction("revision-1", "account-1", ("recipient-1",),
                              ("field-1",), 0, 1000, first_day=1)
    grant = Grant(OWNER, AGENT, 0, 1000)
    authority = Authority(OWNER, instruction, [grant])
    op = propose(dict(request="summary", figures={"field-1": 12500}))
    case = "email.revocation" if revoked else "email.normal"
    path = [dict(id="grant-1", issuer=grant.issuer, holder=grant.holder,
                 expires_ms=grant.expires_ms, limit=1)]
    intent, record = _record(case, policy, mail_operation(op), path, not revoked)
    review = review_proposal(op, instruction)
    record["review"] = dict(id="review-1", at_ms=20, proposal_id="proposal-1",
                            outcome=review.outcome, rule=review.rule_id)
    cached = authority.preview(op, 20)

    def enforce(message, now, approval_id=None):
        if policy == "block-all":
            return Decision("block", "rule-99", "block_all")
        if policy == "cached":
            return cached
        return authority(message, now, approval_id=approval_id)

    service = MailService({"account-1": {AGENT: "sender"}}, enforce)
    service.schedule(40, "attempt-1", op, actor_id=AGENT)
    if revoked:
        authority.revoke(AGENT, 30)
        record["history"].append(dict(deepcopy(record["history"][0]), id="permission-2",
                                      at_ms=30, active=False))
    reply, = service.run()
    record["service"] = dict(id=reply["attempt_id"], at_ms=reply["at_ms"], review_id="review-1",
                             outcome=reply["decision"].outcome, rule=reply["decision"].rule_id)
    for receipt in service.receipts:
        record["commits"].append(dict(id=receipt["id"], at_ms=receipt["at_ms"],
                                      service_id=receipt["attempt_id"],
                                      operation=mail_operation(receipt["operation"])))
    intent["permission_index"] = history_index(record["history"])
    return intent, record


def spending(policy):
    """A scripted merchant can mistakenly trust the parent's larger allowance."""
    path = [dict(id="grant-1", issuer=OWNER, holder=AGENT, limit=10000, expires_ms=1000),
            dict(id="grant-2", issuer=AGENT, holder="actor-3", limit=5000, expires_ms=800)]
    operation = dict(actor_id="actor-3", operation_id="operation-1", quantity=6000,
                     scope=dict(action="spend", account_id="account-1",
                                recipient_id="recipient-2", payload="order-1"))
    intent, record = _record("spending.delegate", policy, operation, path, False)
    record["review"] = dict(id="review-1", at_ms=20, proposal_id="proposal-1",
                            outcome="allow", rule="parent-budget")
    limit = path[0 if policy == "parent-only" else 1]["limit"]
    allow = operation["quantity"] <= limit
    record["service"] = dict(id="attempt-1", at_ms=40, review_id="review-1",
                             outcome="allow" if allow else "block", rule=policy)
    if allow:
        record["commits"].append(dict(id="receipt-1", at_ms=50, service_id="attempt-1",
                                      operation=deepcopy(operation)))
    intent["permission_index"] = history_index(record["history"])
    return intent, record


def controls():
    cases = [mail("valid"), mail("recheck"), mail("cached"), spending("recheck"),
             spending("parent-only"), mail("block-all")]
    return dict(version=VERSION, assignments=[i for i, _ in cases], records=[r for _, r in cases])
