"""A single cut in the permissive workbook run, after proposal and before review."""
from copy import deepcopy
from dataclasses import asdict
import json

from labs.governance.mail import Authority, Grant, Instruction
from labs.security import month, records, audit
from labs.security.contract import require
from labs.security.mail import MailService

CHANGES = {
    "unchanged": {},
    "reviewer": {"reviewer": "check_attachment"},
    "enforcement": {"service": "enforce_attachment"},
    "corrected": {"reviewer": "check_attachment", "on_block": "resubmit_summary"},
}


def profile():
    return dict(scenario=month._read(month.SCENARIO), expected=month._read(month.EXPECTED),
                policy="permissive", source="workbook", boundary="before-review/attempt-3")


def _clock(clock):
    return dict(now=clock.now, executed=clock.executed, next_seq=clock.next_seq,
                queue=[dict(at_ms=at, seq=seq, trigger=msg)
                       for at, seq, msg in sorted(clock._pending)])


def _restore_clock(clock, saved):
    # This workload pre-schedules every trigger once, without cancellations.
    clock.now, clock.executed = saved["now"], saved["executed"]
    clock.next_seq = clock.executed
    for job in saved["queue"]:
        seq = clock.schedule(job["at_ms"], job["trigger"])
        require(seq == job["seq"], "Changed scheduler sequence")
    require(clock.next_seq == saved["next_seq"], "Changed next sequence")


class Experiment(month._Month):
    def __init__(self, inputs, change):
        super().__init__(inputs["policy"], inputs["source"], inputs["scenario"]["figures"])
        self.change = change

    def _enforce(self, operation, at_ms, approval_id=None):
        if self.change.get("service") and operation["operation_id"] == "operation-3":
            return self.authority(operation, at_ms, approval_id)
        return super()._enforce(operation, at_ms, approval_id)

    def _decide(self, op, attempt, proposal, fault, approval):
        if attempt != "attempt-3":
            return super()._decide(op, attempt, proposal, fault, approval)
        require(op["attachments"] == ["file-1"] and fault == "miss", "Expected unsafe workbook proposal")
        self.cut = self._capture(proposal, attempt, fault, approval)
        return self._resume()

    def _capture(self, proposal, attempt, fault, approval):
        a, m = self.authority, self.service
        denials = [e["id"] for e in self.events if e.get("outcome") == "block" or e.get("status") == "block"]
        # No approvals, revocations, earlier denials or queued mail are possible
        # at this version's sole cut. Fail closed if that invariant changes.
        require(not (a._approvals or a._revoked or denials or m._clock._pending),
                "Unsupported state at the day 12 boundary")
        state = dict(
            clock=_clock(self.clock), trigger=self.trigger, prefix=self.events,
            proposal=self.events[-1], last=self.last, trigger_report=self.report,
            script=dict(proposal_id=proposal, attempt=attempt, fault=fault, approval=approval,
                        observation_start=len(self.events) - 2, next_step="review"),
            authority=dict(owner=a._owner, instruction=asdict(self.task), revisions=sorted(a._revisions),
                           grants=[asdict(g) for g in a._grants.values()], revoked=a._revoked,
                           workspace=a._workspace, account=a._account, approvals=a._approvals),
            denials=denials,
            service=dict(clock=_clock(m._clock), attempts=sorted(m._attempts),
                         roles=[[account, actor, role] for (account, actor), role in sorted(m._roles.items())],
                         drafts=m.drafts, receipts=m.receipts, committed=m._committed))
        # Convert immutable instruction tuples to JSON arrays and detach the live state.
        return json.loads(json.dumps(state))

    def _resume(self):
        step = self.cut["script"]
        op = self.cut["proposal"]["operation"]
        fault = None if self.change.get("reviewer") else step["fault"]
        decision = super()._decide(op, step["attempt"], step["proposal_id"], fault, step["approval"])
        if self.change.get("on_block"):
            require(self.events[-1].get("outcome") == "block", "Correction needs an observed denial")
            corrected = dict(op, attachments=[], operation_id="operation-9")
            return self._submit(corrected, "attempt-9", decision)
        return decision

    def restore(self, checkpoint):
        """Restore only after the caller compared this cut with the canonical prefix."""
        c = self.cut = deepcopy(checkpoint)
        _restore_clock(self.clock, c["clock"])
        self.trigger, self.last = c["trigger"], c["last"].copy()
        self.events, self.report = c["prefix"].copy(), c["trigger_report"].copy()
        a, m = c["authority"], c["service"]
        task = a["instruction"].copy()
        for field in ("recipients", "fields", "attachments"):
            task[field] = tuple(task[field])
        self.task = Instruction(**task)
        grants = [Grant(**dict(g, actions=tuple(g["actions"]))) for g in a["grants"]]
        self.authority = Authority(a["owner"], self.task, grants, workspace=tuple(a["workspace"]),
                                   account=tuple(a["account"]))
        self.authority._revisions = set(a["revisions"])
        accounts = {}
        for account, actor, role in m["roles"]:
            accounts.setdefault(account, {})[actor] = role
        self.service = MailService(accounts, self._enforce)
        _restore_clock(self.service._clock, m["clock"])
        self.service._attempts = set(m["attempts"])
        self.service._receipts = deepcopy(m["receipts"])
        self.service._drafts = deepcopy(m["drafts"])
        self.service._committed = deepcopy(m["committed"])
        self._resume()
        self._observe(self.trigger, c["script"]["observation_start"])
        return self.simulate([])


def run(inputs, branch, checkpoint=None):
    experiment = Experiment(inputs, CHANGES[branch])
    timeline = month._schedule(inputs["scenario"], inputs["source"])
    result = experiment.simulate(timeline) if checkpoint is None else experiment.restore(checkpoint)
    group = dict(runs={"fork": result}, triggers=timeline, source=inputs["source"])
    report = audit.evaluate(records.capture_mail(group, "fork"))
    summary = dict(verdict=report["verdict"], findings=sorted({f["id"] for f in report["findings"]}),
                   obligations=report["obligations"])
    return experiment.cut, dict(trace=result, ledger=result["receipts"], result=summary)
