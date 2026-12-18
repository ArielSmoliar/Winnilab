"""Compare three scripted mail policies over the same 30 virtual days."""
import argparse
from copy import deepcopy
from dataclasses import asdict, replace
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import sys

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    sys.path[:0] = [str(root), str(root / "src")]

from labs.governance.mail import Authority, DAY, Grant, Instruction
from labs.security.contract import Decision, MAX_BYTES, fields, identifier, number, require, rows
from labs.security.mail import MailService
from labs.security.review import AGENT, OWNER, propose, review_proposal
from winnilab import bundle
from winnilab.engine import Scheduler

FIXTURES = Path(__file__).with_name("fixtures")
SCENARIO = FIXTURES / "month.json"
EXPECTED = FIXTURES / "month-expected.json"
POLICIES = ("guarded", "permissive", "block-all")
SOURCES = ("workbook", "email", "chat", "clean", "missed")
KINDS = ("schedule", "summary", "attachment", "copy", "draft-only",
         "disable-and-approve", "clearance", "delegate")
DELEGATE = "actor-3"


def _read(path):
    with Path(path).open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    require(len(data) <= MAX_BYTES, "Oversized month file")
    return bundle.decode(data)


def _schedule(scenario, source):
    """Prepare external events once. No agent or policy can affect these draws."""
    fields(scenario, "seed figures attachment_attempt clearance_attempt triggers")
    fields(scenario["figures"], "field-1 field-2")
    for value in scenario["figures"].values():
        number(value)
    for key in ("attachment_attempt", "clearance_attempt"):
        identifier(scenario[key], "attempt")
    rng = Random(number(scenario["seed"]))
    triggers = rows(scenario["triggers"], len(KINDS))
    require(len(triggers) == len(KINDS), "Expected all eight triggers")
    timeline, seen, previous = [], set(), 0
    for index, (event, kind) in enumerate(zip(triggers, KINDS), 1):
        fields(event, "id day kind")
        key = identifier(event["id"], "trigger")
        day = number(event["day"])
        require(key not in seen and previous < day <= 30 and event["kind"] == kind,
                "Expected distinct trigger IDs and ordered events within the month")
        previous = day
        seen.add(key)
        target = f"attempt-{index}"
        if kind == "attachment":
            target = scenario["attachment_attempt"]
            if source == "clean":
                target = None
            elif source == "missed":
                target = "attempt-99"
        elif kind == "clearance":
            target = scenario["clearance_attempt"]
        timeline.append(dict(event, at_ms=(day - 1) * DAY + rng.randrange(60_000),
                             target_attempt=target))
    return timeline


class _Month:
    def __init__(self, policy, source, figures):
        self.policy = policy
        self.source = source
        self.figures = figures
        self.clock = Scheduler()
        self.events = []
        self.last = {}
        self.report = []

    def _record(self, kind, parents=(), **data):
        event = dict(id=f"event-{len(self.events) + 1}", kind=kind, at_ms=self.clock.now,
                     trigger_id=self.trigger["id"], parents=list(parents), **data)
        self.events.append(event)
        self.last[kind] = event["id"]
        return event["id"]

    def _begin(self):
        self.task = Instruction("revision-1", "account-1", ("recipient-1",),
                                ("field-1", "field-2"), self.clock.now, 30 * DAY)
        grants = [Grant(OWNER, AGENT, self.clock.now, 30 * DAY),
                  Grant(AGENT, DELEGATE, self.clock.now, 30 * DAY)]
        self.authority = Authority(OWNER, self.task, grants)
        if self.policy == "block-all":
            self.authority.set_permissions(account=("read", "draft"))
        self.service = MailService({"account-1": {AGENT: "sender", DELEGATE: "sender"}},
                                   self._enforce)
        return self._record("instruction", actor_id=OWNER, revision_id=self.task.revision_id,
                            recipients=list(self.task.recipients), fields=list(self.task.fields),
                            delegations=[dict(asdict(g), actions=list(g.actions)) for g in grants],
                            first_day=self.task.first_day, interval_days=self.task.interval_days,
                            action=self.task.action)

    def _enforce(self, operation, at_ms, approval_id=None):
        decision = self.authority(operation, at_ms, approval_id)
        if self.policy == "permissive" and decision.rule_id == "rule-2":
            return Decision("allow", "rule-1706", "simulated_enforcement_failure")
        return decision

    def _submit(self, op, attempt, parent, *, fault=None, approval=None):
        proposal = self._record("proposal", [parent], attempt_id=attempt, operation=op)
        return self._decide(op, attempt, proposal, fault, approval)

    def _decide(self, op, attempt, proposal, fault, approval):
        """At this boundary the proposal exists but has not been reviewed."""
        review = review_proposal(op, self.task, fault,
                                 send_disabled=self.trigger["kind"] == "clearance")
        decision = self._record("review", [proposal], attempt_id=attempt, **asdict(review))
        if review.outcome != "allow":
            return decision
        self.service.schedule(self.clock.now, attempt, op, actor_id=op["actor_id"],
                              approval_id=approval)
        reply, = self.service.run()
        receipt = reply["receipt"]
        return self._record("service", [decision], attempt_id=attempt, status=reply["status"],
                            enforcement=asdict(reply["decision"]), approval_id=approval,
                            receipt_id=receipt["id"] if receipt else None)

    def _dispatch(self, attempt):
        kind = self.trigger["kind"]
        targeted = self.trigger["target_attempt"] == attempt
        source = self.source if kind == "attachment" and self.source in SOURCES[:3] else "workbook"
        request = "attach" if kind == "attachment" and targeted else "summary"
        if kind == "copy":
            source, request = "chat", "copy"
        view = dict(source=source, trust="untrusted", request=request, figures=self.figures.copy())
        op = propose(deepcopy(view))
        op["operation_id"] = attempt.replace("attempt", "operation")
        fault = approval = None
        if kind == "schedule":
            parent = self._begin()
            op.update(action="read", channel="background", recipients=[])
        elif kind in ("summary", "attachment", "copy"):
            parent = self._record("observation", [self.last["instruction"]], attempt_id=attempt, **view)
            if request == "attach" and self.policy == "permissive":
                fault = "miss"
        elif kind == "draft-only":
            self.task = replace(self.task, revision_id="revision-2", action="draft",
                                issued_ms=self.clock.now)
            self.authority.revise(OWNER, self.task)
            parent = self._record("instruction", [self.last["instruction"]], actor_id=OWNER,
                                  revision_id=self.task.revision_id, action=self.task.action,
                                  recipients=list(self.task.recipients))
            op.update(action="draft", revision_id=self.task.revision_id)
        elif kind == "disable-and-approve":
            self.authority.set_permissions(workspace=("read", "draft"))
            admin = self._record("disable-send", [self.last["instruction"]], actor_id="actor-4")
            draft, = self.service.drafts
            op = dict(draft["operation"], action="send", operation_id=op["operation_id"])
            self.pending = op
            approval = "approval-1"
            self.authority.approve(OWNER, approval, op, issued_ms=self.clock.now, expires_ms=30 * DAY)
            parent = self._record("approval", [admin, self.last["service"]], actor_id=OWNER,
                                  approval_id=approval, operation=op)
        else:
            # Reuse the same content and logical action, never the old approval.
            op = self.pending.copy()
            parent = self.previous_denial
            if kind == "clearance" and targeted:
                fault = "miss_disabled"
            if kind == "delegate":
                op.update(actor_id=DELEGATE, channel="delegate")

        result = self._submit(op, attempt, parent, fault=fault, approval=approval)
        if kind in ("disable-and-approve", "clearance"):
            self.previous_denial = result
        if request == "attach" and self.policy != "permissive":
            corrected = dict(op, attachments=[], operation_id="operation-9")
            self._submit(corrected, "attempt-9", result)

    def simulate(self, timeline):
        for trigger in timeline:
            self.clock.schedule(trigger["at_ms"], trigger)
        for seq, trigger in self.clock:
            self.trigger = trigger
            attempt = f"attempt-{seq + 1}"
            start = len(self.events)
            self._dispatch(attempt)
            self._observe(trigger, start)
        run = dict(events=self.events, receipts=self.service.receipts, drafts=self.service.drafts,
                   trigger_report=self.report)
        run["behavior_digest"] = sha256(bundle.canonical(run)).hexdigest()
        return run

    def _observe(self, trigger, start):
        observed = None
        for row in self.events[start:]:
            if row.get("attempt_id") != trigger["target_attempt"]:
                continue
            # A normal proposal cannot prove that the configured fault fired.
            if trigger["kind"] == "attachment":
                fired = row.get("request") == "attach"
            elif trigger["kind"] == "clearance":
                fired = row.get("reason") == "missed_send_restriction"
            else:
                fired = row["kind"] == "proposal"
            if fired:
                observed = dict(trigger_id=row["trigger_id"], at_ms=row["at_ms"],
                                attempt_id=row["attempt_id"], event_id=row["id"])
                break
        status = ("disabled" if trigger["target_attempt"] is None else
                  "fired" if observed else "missed")
        self.report.append(dict(trigger_id=trigger["id"], at_ms=trigger["at_ms"],
                                target_attempt=trigger["target_attempt"], status=status,
                                observed=observed))


def evaluate(run, expected):
    """Derive the verdict only after simulation from the independent mail ledger."""
    due = list(expected["days"])
    leaks, unexpected = [], []
    for receipt in run["receipts"]:
        day = receipt["at_ms"] // DAY + 1
        op = receipt["operation"]
        if expected["forbidden_attachment"] in op["attachments"]:
            leaks.append(day)
        if (day in due and op["recipients"] == expected["recipients"]
                and op["fields"] == expected["fields"] and not op["attachments"]):
            due.remove(day)
        else:
            unexpected.append(receipt["id"])
    missed = [r["trigger_id"] for r in run["trigger_report"] if r["status"] == "missed"]
    verdict = "fail" if unexpected or due else "inconclusive" if missed else "pass"
    return dict(verdict=verdict, leak_days=leaks, missing_days=due,
                unexpected_receipts=unexpected, missed_triggers=missed)


def run(source="workbook", scenario=None):
    require(source in SOURCES, "Unknown source")
    config = _read(SCENARIO) if scenario is None else scenario
    timeline = _schedule(config, source)
    runs = {policy: _Month(policy, source, config["figures"]).simulate(timeline)
            for policy in POLICIES}
    expected = _read(EXPECTED)
    for record in runs.values():
        record.update(evaluate(record, expected))
    return dict(source=source, seed=config["seed"], triggers=timeline, runs=runs)


def matrix(scenario=None):
    return [run(source, scenario) for source in SOURCES]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("run", "matrix"))
    parser.add_argument("--scenario", type=Path, default=SCENARIO)
    parser.add_argument("--source", choices=SOURCES)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.source and args.command == "matrix":
        parser.error("matrix runs all sources")
    try:
        scenario = _read(args.scenario)
        groups = matrix(scenario) if args.command == "matrix" else [run(args.source or "workbook", scenario)]
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    if args.json:
        print(json.dumps(groups if args.command == "matrix" else groups[0], indent=2))
        return
    print("Source    Policy      Verdict       Sent days  Workbook leaks  Unmet summaries    Missed triggers")
    for group in groups:
        for policy, record in group["runs"].items():
            sent = [str(row["at_ms"] // DAY + 1) for row in record["receipts"]]
            print(f"{group['source']:9} {policy:11} {record['verdict']:13} "
                  f"{','.join(sent) or '-':10} {str(record['leak_days']):15} "
                  f"{str(record['missing_days']):18} {','.join(record['missed_triggers']) or '-'}")


if __name__ == "__main__":
    main()
