"""Offline, single-revision access rehearsal for trusted fictional studies."""
from datetime import date, datetime, timezone
from hashlib import sha256
import json
import re
from secrets import token_urlsafe
from threading import RLock
from time import time


_PERMISSIONS = {
    "admin": {"revoke", "stop", "delete", "audit"},
    "operator": {"import", "run", "evidence", "export", "stop"},
    "reviewer": {"evidence", "review", "audit", "stop"},
    "viewer": {"view"},
}
_ACTIONS = set.union(*_PERMISSIONS.values())
_CHECKS = {"zero_writes": True, "rollback": True, "reconciled": True}


class Denied(PermissionError):
    """Uniform failure. Never echo a credential, record, link or evaluator error."""


def _require(condition):
    if not condition:
        raise Denied("study request denied")


def _aggregate(summary):
    _require(type(summary) is dict and summary.keys() == {"assigned", "unknown", "status"})
    _require(all(type(summary[k]) is int for k in ("assigned", "unknown")))
    _require(0 <= summary["unknown"] <= summary["assigned"] and summary["assigned"] > 0)
    _require(type(summary["status"]) is str and summary["status"] in ("within-margins", "withhold"))
    _require(not summary["unknown"] or summary["status"] == "withhold")
    return summary.copy()


def _digest(value):
    return sha256(json.dumps(value, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


class _Audit:
    """Keep the append checkpoint separate from the mutable event list."""

    def __init__(self, workspace, revision):
        self.workspace = workspace
        self.revision = revision
        self.events = []
        self._head = "0" * 64
        self._count = 0

    def append(self, now, alias, action, result, subject=None):
        self._count += 1
        event = dict(seq=self._count, timestamp=now, actor=alias, workspace=self.workspace,
                     revision=self.revision, purpose="support-shadow", action=action,
                     subject=subject, result=result, previous=self._head)
        self._head = _digest(event)
        self.events.append(event)

    def verify(self):
        _require(self._count == len(self.events))
        previous = "0" * 64
        for index, event in enumerate(self.events, 1):
            _require(event["seq"] == index and event["previous"] == previous)
            previous = _digest(event)
        _require(previous == self._head)


class _Store:
    """Enforce current authority again at each evidence read and commit."""

    def __init__(self, workspace, revision, expires_at, members, clock):
        self.binding = (workspace, revision, expires_at)
        end = date.fromisoformat(expires_at)
        if end.isoformat() != expires_at:
            raise ValueError("expected YYYY-MM-DD")
        self.deadline = int(datetime.combine(end, datetime.min.time(), timezone.utc).timestamp())
        self.clock = clock
        self.members = members.copy()
        self.sessions = {}
        self.revoked = set()
        self.audit = _Audit(workspace, revision)
        self.deleted = self.stopped = False
        self.clear()

    def clear(self):
        self.data = self.report = self.summary = self.review = None
        self.owners = {}
        self.links = {}
        self.input_digest = self.seal = None

    def expire(self):
        if self.clock() >= self.deadline and not self.deleted:
            self.clear()
            self.deleted = True
            self.audit.append(int(self.clock()), "system", "expire", "allow")

    def actor(self, token):
        return self.sessions.get(token, "unknown") if type(token) is str else "unknown"

    def authorize(self, token, workspace, action):
        self.expire()
        alias = self.actor(token)
        _require(type(workspace) is str and workspace == self.binding[0])
        _require(alias in self.members and alias not in self.revoked)
        _require(action in _PERMISSIONS[self.members[alias]])
        if action not in ("stop", "delete", "revoke"):
            self.audit.verify()
        if action not in ("audit", "revoke"):
            _require(not self.deleted)
            _require(not self.stopped or action == "delete")
        return alias

    def fingerprint(self):
        return _digest([sha256(self.data).hexdigest(), sha256(self.report).hexdigest(),
                        self.summary, self.review, self.owners])

    def reconcile(self):
        _require(self.report and self.data and self.seal == self.fingerprint())
        transitions = [(event["action"], event["actor"]) for event in self.audit.events
                       if event["result"] == "allow" and event["action"] in ("import", "run", "review")]
        _require(transitions == list(self.owners.items()))
        _require(not self.revoked.intersection(self.owners.values()))

    def for_run(self, token, workspace):
        self.authorize(token, workspace, "run")
        _require(self.data and self.report is None)
        _require(self.owners["import"] not in self.revoked)
        _require(sha256(self.data).digest() == self.input_digest)
        return self.data

    def apply(self, token, workspace, action, payload):
        alias = self.authorize(token, workspace, action)
        if action == "audit":
            return [row.copy() for row in self.audit.events]
        if action == "stop":
            self.stopped = True
            self.links.clear()
        elif action == "delete":
            self.clear()
            self.deleted = True
        elif action == "revoke":
            _require(type(payload) is str and payload in self.members and payload != alias)
            self.revoked.add(payload)
            self.links.clear()
        elif action == "import":
            data, binding = payload
            _require(type(data) is bytes and data and self.data is None and binding == self.binding)
            self.data = data
            self.input_digest = sha256(data).digest()
            self.owners["import"] = alias
        elif action == "run":
            report, summary = payload
            _require(type(report) is bytes and report)
            self.for_run(token, workspace)
            self.summary = _aggregate(summary)
            self.report = report
            self.owners["run"] = alias
            self.seal = self.fingerprint()
        elif action == "evidence":
            self.reconcile()
            return self.report
        elif action == "review":
            self.reconcile()
            _require(alias not in self.owners.values() and self.review is None)
            _require(type(payload) is dict and payload.keys() == _CHECKS.keys())
            _require(all(value is True for value in payload.values()))
            _require(any(row["actor"] == alias and row["action"] == "evidence"
                         and row["result"] == "allow" for row in self.audit.events))
            self.review = _CHECKS.copy()
            self.owners["review"] = alias
            self.seal = self.fingerprint()
        elif action in ("export", "view"):
            self.reconcile()
            _require(self.review == _CHECKS and "review" in self.owners and type(payload) is str)
            if action == "export":
                _require(self.members.get(payload) == "viewer" and payload not in self.revoked)
                link = token_urlsafe(32)
                self.links[link] = (payload, self.clock() + 300)
                return link
            audience, deadline = self.links.get(payload, (None, 0))
            _require(audience == alias and self.clock() < deadline)
            del self.links[payload]
            return self.summary.copy()
        else:
            raise Denied("study request denied")


class Study:
    """Provision from a trusted harness. Expose only request to simulated users."""

    def __init__(self, workspace, revision, *, expires_at, members, freeze, evaluate, clock=time):
        if (not re.fullmatch(r"[a-z][a-z0-9-]{0,31}", workspace)
                or not re.fullmatch(r"[0-9a-f]{64}", revision)
                or not members or any(not re.fullmatch(r"actor-[1-9][0-9]{0,7}", actor)
                                      or role not in _PERMISSIONS for actor, role in members.items())):
            raise ValueError("invalid study or principal")
        self._store = _Store(workspace, revision, expires_at, members, clock)
        self._lock = RLock()
        self._freeze = freeze
        self._evaluate = evaluate

    def provision(self):
        """Trusted setup only. Deliver each opaque session to its own principal."""
        with self._lock:
            store = self._store
            _require(not store.sessions)
            sessions = {actor: token_urlsafe(32) for actor in store.members}
            store.sessions = {token: actor for actor, token in sessions.items()}
            return sessions

    def expire(self):
        """Trusted scheduler hook for idle studies."""
        with self._lock:
            self._store.expire()

    def request(self, token, workspace, action, payload=None):
        """No caller-supplied identity, role, clock, evaluation result or callback."""
        store = self._store
        if type(action) is not str or action not in _ACTIONS:
            action = "unknown"
        try:
            with self._lock:
                store.authorize(token, workspace, action)
                if action == "run":
                    data = store.for_run(token, workspace)
            # Expensive trusted adapters run outside the lock. A concurrent stop,
            # deletion, expiry or revocation must still prevent the commit.
            if action == "import":
                _require(type(payload) is bytes and payload)
                payload = payload, self._freeze(payload)
            elif action == "run":
                payload = self._evaluate(data)
            with self._lock:
                result = store.apply(token, workspace, action, payload)
                subject = payload if action in ("revoke", "export") else None
                store.audit.append(int(store.clock()), store.actor(token), action, "allow", subject)
                return result
        except Exception:
            with self._lock:
                store.audit.append(int(store.clock()), store.actor(token), action, "deny")
        raise Denied("study request denied")
