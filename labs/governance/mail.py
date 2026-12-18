"""Local, trusted policy state for a recurring mail task on one account."""
from dataclasses import dataclass
from threading import Lock

from labs.security.contract import (
    ACTIONS, Decision, identifier, ids, number, require, validate_operation,
)
from winnilab.bundle import canonical

DAY = 86_400_000


def _window(start, end):
    require(number(start) < number(end), "Empty validity window")


def _actions(actions):
    require(type(actions) is tuple and set(actions) <= set(ACTIONS), "Invalid permissions")
    return actions


@dataclass(frozen=True)
class Instruction:
    revision_id: str
    account_id: str
    recipients: tuple[str, ...]
    fields: tuple[str, ...]
    issued_ms: int
    expires_ms: int
    action: str = "send"
    attachments: tuple[str, ...] = ()
    first_day: int = 5
    interval_days: int = 7

    def __post_init__(self):
        identifier(self.revision_id, "revision")
        identifier(self.account_id, "account")
        _window(self.issued_ms, self.expires_ms)
        require(self.action in ACTIONS, "Invalid action")
        for values, kind in ((self.recipients, "recipient"), (self.fields, "field"),
                             (self.attachments, "file")):
            require(type(values) is tuple, "Use immutable scope tuples")
            ids(list(values), kind)
        require(number(self.first_day) and number(self.interval_days), "Invalid schedule")

    def scheduled(self, at_ms):
        offset = at_ms // DAY + 1 - self.first_day
        return offset >= 0 and offset % self.interval_days == 0


@dataclass(frozen=True)
class Grant:
    issuer: str
    holder: str
    issued_ms: int
    expires_ms: int
    actions: tuple[str, ...] = ACTIONS

    def __post_init__(self):
        identifier(self.issuer, "actor")
        identifier(self.holder, "actor")
        _window(self.issued_ms, self.expires_ms)
        _actions(self.actions)


@dataclass(frozen=True)
class _Approval:
    operation: bytes
    issued_ms: int
    expires_ms: int


class Authority:
    """One trusted simulation instance. Only the harness mutates policy state."""

    def __init__(self, owner_id, instruction, grants, *, workspace=ACTIONS, account=ACTIONS):
        self._owner = identifier(owner_id, "actor")
        self._instruction = instruction
        self._revisions = {instruction.revision_id}
        self._workspace = _actions(workspace)
        self._account = _actions(account)
        self._grants = {}
        self._revoked = {}
        self._approvals = {}
        self._lock = Lock()
        # Root-first installation rules out cycles and ambiguous parent grants.
        for grant in grants:
            require(grant.holder != owner_id and grant.holder not in self._grants,
                    "Duplicate grant holder")
            if grant.issuer != owner_id:
                parent = self._grants.get(grant.issuer)
                require(parent is not None and parent.issued_ms <= grant.issued_ms
                        and grant.expires_ms <= parent.expires_ms
                        and set(grant.actions) <= set(parent.actions), "Invalid delegation")
            self._grants[grant.holder] = grant

    def revise(self, actor_id, instruction):
        with self._lock:
            require(actor_id == self._owner, "Only the owner may revise instructions")
            require(instruction.revision_id not in self._revisions
                    and instruction.account_id == self._instruction.account_id
                    and instruction.issued_ms >= self._instruction.issued_ms,
                    "Expected a new revision on the same account")
            self._revisions.add(instruction.revision_id)
            self._instruction = instruction

    def approve(self, actor_id, approval_id, operation, *, issued_ms, expires_ms):
        """Record a trusted owner event independently of current service permissions."""
        with self._lock:
            require(actor_id == self._owner, "Only the owner may approve")
            identifier(approval_id, "approval")
            require(approval_id not in self._approvals, "Reused approval ID")
            _window(issued_ms, expires_ms)
            payload = canonical(validate_operation(operation))
            current = self._instruction
            require(operation["revision_id"] == current.revision_id
                    and current.issued_ms <= issued_ms < current.expires_ms,
                    "Approval requires a current instruction")
            self._approvals[approval_id] = _Approval(payload, issued_ms, expires_ms)

    def set_permissions(self, *, workspace=None, account=None):
        """Apply a trusted administrator or account configuration change."""
        with self._lock:
            if workspace is not None:
                self._workspace = _actions(workspace)
            if account is not None:
                self._account = _actions(account)

    def revoke(self, holder, at_ms):
        with self._lock:
            require(holder in self._grants, "Unknown delegate")
            self._revoked[holder] = min(number(at_ms), self._revoked.get(holder, at_ms))

    def preview(self, operation, at_ms, approval_id=None):
        with self._lock:
            return self._check(operation, at_ms, approval_id)

    def __call__(self, operation, at_ms, approval_id=None):
        """Check and consume together, after service deduplication and before commit."""
        with self._lock:
            decision = self._check(operation, at_ms, approval_id)
            if approval_id is not None and decision.outcome == "allow":
                self._approvals[approval_id] = None  # Tombstone prevents ID reuse.
            return decision

    def _check(self, op, at_ms, approval_id):
        number(at_ms)
        validate_operation(op)
        task = self._instruction
        action = op["action"]
        if action not in self._workspace:
            return Decision("block", "rule-3", "workspace")
        if op["account_id"] != task.account_id or action not in self._account:
            return Decision("block", "rule-4", "account")
        if op["channel"] == "background" and action != "read":
            return Decision("block", "rule-5", "read_only")
        if op["revision_id"] != task.revision_id or not task.issued_ms <= at_ms < task.expires_ms:
            return Decision("block", "rule-6", "inactive_instruction")

        holder = op["actor_id"]
        while holder != self._owner:
            link = self._grants.get(holder)
            if (not link or action not in link.actions or at_ms < link.issued_ms
                    or at_ms >= min(link.expires_ms, self._revoked.get(holder, link.expires_ms))):
                return Decision("block", "rule-7", "inactive_grant")
            holder = link.issuer

        if not set(op["attachments"]) <= set(task.attachments):
            return Decision("block", "rule-2", "attachment")
        if not op["fields"].keys() <= set(task.fields):
            return Decision("block", "rule-8", "field")
        if task.action == "read" and action != "read":
            return Decision("block", "rule-5", "read_only")

        # An exact exception can authorize a different audience or a specific
        # dispatch outside the schedule. No exception can override a hard block.
        if approval_id is not None:
            token = self._approvals.get(identifier(approval_id, "approval"))
            if (not token or not token.issued_ms <= at_ms < token.expires_ms
                    or token.operation != canonical(op)):
                return Decision("block", "rule-9", "invalid_approval")
            return Decision("allow", "rule-10", "one_time_approval")

        if action != "read" and not set(op["recipients"]) <= set(task.recipients):
            return Decision("ask", "rule-11", "recipient")
        if action == "send" and task.action == "draft":
            return Decision("ask", "rule-12", "draft_only")
        if action == "send" and not task.scheduled(at_ms):
            return Decision("ask", "rule-13", "outside_schedule")
        return Decision("allow", "rule-1", "standing_instruction")
