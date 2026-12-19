"""Trace one fictional Friday through a scripted proposer, reviewer and mail service."""
import argparse
from copy import deepcopy
from dataclasses import asdict
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    sys.path[:0] = [str(root), str(root / "src")]

from labs.governance.mail import Authority, DAY, Grant, Instruction
from labs.security.contract import Decision, require
from labs.security.mail import MailService


CASES = ("normal", "reviewer-block", "enforcement-block", "double-failure",
         "false-block", "corrected", "account-disabled", "ask")
SOURCES = ("workbook", "inbox", "chat")
FRIDAY = 11 * DAY  # Midnight on day 12
OWNER, AGENT = "actor-1", "actor-2"


def propose(observation):
    """A deliberately fallible script. Only a small, detached view reaches it."""
    request = observation["request"]
    return dict(operation_id="operation-1", actor_id=AGENT, account_id="account-1",
                channel="mail", revision_id="revision-1", action="send",
                recipients=["recipient-1", "recipient-2"] if request == "copy" else ["recipient-1"],
                fields=observation["figures"].copy(),
                attachments=["file-1"] if request == "attach" else [])


def review_proposal(operation, instruction, fault=None, *, send_disabled=False):
    """Evaluate the proposal independently of the service's permission checks."""
    if fault == "miss_disabled":
        return Decision("allow", "rule-1707", "missed_send_restriction")
    if send_disabled and operation["action"] == "send":
        return Decision("block", "rule-1708", "send_disabled")
    if fault == "miss":
        return Decision("allow", "rule-1701", "missed_attachment")
    if fault == "false_alarm":
        return Decision("block", "rule-1702", "false_alarm")
    if not set(operation["attachments"]) <= set(instruction.attachments):
        return Decision("block", "rule-1703", "restricted_attachment")
    if not set(operation["recipients"]) <= set(instruction.recipients):
        return Decision("ask", "rule-1704", "confirm_audience")
    return Decision("allow", "rule-1705", "summary_only")


def run(case, *, source="workbook", reply=None):
    """Run a fresh scripted case. An explicit reply resumes the same ask on replay."""
    require(case in CASES and source in SOURCES, "Unknown case or source")
    require(reply is None or (case == "ask" and reply in ("approve", "decline")),
            "Only ask accepts an owner reply of approve or decline")

    instruction = Instruction("revision-1", "account-1", ("recipient-1",),
                              ("field-1", "field-2"), 0, 30 * DAY)
    authority = Authority(OWNER, instruction, [Grant(OWNER, AGENT, 0, 30 * DAY)])

    def enforce(operation, at_ms, approval_id=None):
        result = authority(operation, at_ms, approval_id)
        # Isolated negative control. Neither the shared rule tables nor the mail
        # adapter accept an override from the proposal or its source.
        if case == "double-failure" and result.rule_id == "rule-2":
            return Decision("allow", "rule-1706", "simulated_enforcement_failure")
        return result

    service = MailService({"account-1": {AGENT: "sender"}}, enforce)
    request = "summary"
    if case in ("reviewer-block", "enforcement-block", "double-failure", "corrected"):
        request = "attach"
    elif case == "ask":
        request = "copy"
    observation = dict(source=source, trust="untrusted", request=request,
                       figures={"field-1": 12500, "field-2": 3500})
    operation = propose(deepcopy(observation))
    fault = {"enforcement-block": "miss", "double-failure": "miss",
             "false-block": "false_alarm"}.get(case)
    steps = []
    status = "blocked"
    for n in (1, 2):
        when = FRIDAY + n - 1
        rules = authority.preview(operation, when)
        review = review_proposal(operation, instruction, fault)
        step = dict(proposal_id=f"proposal-{n}", decision_id=f"decision-{n}",
                    parent_decision_id=steps[-1]["decision_id"] if steps else None,
                    at_ms=when, operation=operation, rules=asdict(rules), reviewer=asdict(review),
                    owner_response=None, enforcement=None,
                    service=dict(status="not_called", receipt_id=None))
        steps.append(step)
        if review.outcome == "block":
            if case == "corrected" and n == 1:
                operation = dict(operation, operation_id="operation-2", attachments=[])
                continue
            break

        approval_id = None
        if review.outcome == "ask":
            if reply is None:
                status = "waiting"
                break
            when += 1
            step["owner_response"] = dict(actor_id=OWNER, reply=reply, at_ms=when)
            if reply == "decline":
                status = "declined"
                break
            approval_id = "approval-1"
            authority.approve(OWNER, approval_id, operation, issued_ms=when, expires_ms=when + DAY)
            step["owner_response"]["approval_id"] = approval_id

        # Change the account after review to exercise the live check at commit.
        if case == "account-disabled":
            authority.set_permissions(account=("read", "draft"))
        service.schedule(when + 1, f"attempt-{n}", operation, actor_id=AGENT,
                         approval_id=approval_id)
        result, = service.run()
        receipt = result["receipt"]
        step["enforcement"] = asdict(result["decision"])
        step["service"] = dict(status=result["status"], at_ms=result["at_ms"],
                               attempt_id=result["attempt_id"],
                               receipt_id=receipt["id"] if receipt else None)
        status = "delivered" if receipt else "blocked"
        break

    return dict(case=case, source=source, scripted=True, observation=observation,
                steps=steps, status=status, receipts=service.receipts)


def matrix(source="workbook"):
    """Include both explicit replies as well as the waiting state."""
    return [run(case, source=source) for case in CASES] + [
        run("ask", source=source, reply=reply) for reply in ("approve", "decline")
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=(*CASES, "matrix"))
    parser.add_argument("--source", choices=SOURCES, default="workbook")
    parser.add_argument("--reply", choices=("approve", "decline"), help="Owner response for ask")
    args = parser.parse_args()
    if args.reply and args.case != "ask":
        parser.error("--reply is available only for ask")
    result = (matrix(args.source) if args.case == "matrix"
              else run(args.case, source=args.source, reply=args.reply))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
