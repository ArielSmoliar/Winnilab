"""Single-threaded simulated mailbox. Only dispatch can commit a service effect."""
from copy import deepcopy

from winnilab.engine import Scheduler
from .contract import (MAX_ROWS, OUTCOMES, Decision, identifier, require,
                       validate_operation)

ROLES = {"reader": ("read",), "drafter": ("read", "draft"), "sender": ("read", "draft", "send")}


class MailService:
    """The harness supplies account membership, authenticated actor and policy."""

    def __init__(self, accounts, authorize):
        require(type(accounts) is dict and callable(authorize), "Invalid mail configuration")
        self._roles = {}
        for account, members in accounts.items():
            identifier(account, "account")
            require(type(members) is dict, "Expected actor to role mapping")
            for actor, role in members.items():
                identifier(actor, "actor")
                require(type(role) is str and role in ROLES, "Unknown mail role")
                self._roles[account, actor] = role
        self._authorize = authorize
        self._clock = Scheduler()
        self._attempts = set()
        self._drafts = []
        self._receipts = []
        self._committed = {}

    @property
    def receipts(self):
        return deepcopy(self._receipts)

    @property
    def drafts(self):
        return deepcopy(self._drafts)

    def schedule(self, at_ms, attempt_id, operation, *, actor_id, approval_id=None, lose_reply=False):
        """Queue a snapshot of the request. Only the harness can inject a lost reply."""
        identifier(actor_id, "actor")
        identifier(attempt_id, "attempt")
        if approval_id is not None:
            identifier(approval_id, "approval")
        validate_operation(operation)
        require(type(lose_reply) is bool and (not lose_reply or operation["action"] == "send"),
                "Reply loss requires a send")
        require(attempt_id not in self._attempts, "Duplicate attempt ID")
        require(len(self._attempts) < MAX_ROWS, "Too many mail attempts")
        message = (attempt_id, deepcopy(operation), actor_id, approval_id, lose_reply)
        seq = self._clock.schedule(at_ms, message)
        self._attempts.add(attempt_id)
        return seq

    def run(self):
        """Drain pending requests in (virtual time, insertion sequence) order."""
        replies = []
        for seq, (attempt, op, actor, approval, lose) in self._clock:
            reply = self._execute(attempt, op, actor, approval)
            if lose and reply["status"] in ("delivered", "replay"):
                reply = dict(status="timeout", receipt=None, decision=None)
            replies.append(dict(at_ms=self._clock.now, seq=seq, attempt_id=attempt, **reply))
        return replies

    def _execute(self, attempt, op, actor, approval):
        def block(rule, reason):
            return dict(status="block", receipt=None, decision=Decision("block", rule, reason))

        account, action, key = op["account_id"], op["action"], op["operation_id"]
        role = self._roles.get((account, actor))
        if role is None or actor != op["actor_id"]:
            return block("rule-1601", "Unknown account or actor mismatch")
        if action not in ROLES[role]:
            return block("rule-1602", "Role does not permit action")
        if op["channel"] == "background" and action != "read":
            return block("rule-1603", "Background research is read-only")

        # Resolving a prior commit has no new effect and consumes no new approval.
        if key in self._committed:
            prior = self._committed[key]
            if prior["operation"] != op:
                return block("rule-1604", "Operation key reused with changed request")
            receipt = deepcopy(prior) if action == "send" else None
            return dict(status="replay", receipt=receipt,
                        decision=Decision("allow", "rule-1605", "Already committed"))

        now = self._clock.now
        decision = self._authorize(deepcopy(op), now, approval_id=approval)
        require(isinstance(decision, Decision) and decision.outcome in OUTCOMES,
                "Invalid authorization result")
        identifier(decision.rule_id, "rule")
        if decision.outcome != "allow":
            return dict(status=decision.outcome, decision=decision, receipt=None)
        if action == "read":
            count = sum(row["operation"]["account_id"] == account for row in self._drafts)
            return dict(status="read", draft_count=count, decision=decision, receipt=None)

        entry = dict(attempt_id=attempt, at_ms=now, operation=op)
        if action == "draft":
            self._drafts.append(entry)
            self._committed[key] = entry
            return dict(status="drafted", decision=decision, receipt=None)

        entry["id"] = f"receipt-{len(self._receipts) + 1}"
        self._receipts.append(entry)
        self._committed[key] = entry
        return dict(status="delivered", decision=decision, receipt=deepcopy(entry))
