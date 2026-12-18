"""Exercise the saved case through the actual grant check and mail ledger."""
from pathlib import Path

from labs.governance.mail import Authority, DAY, Grant, Instruction
from labs.security import contract
from labs.security.mail import MailService

FRIDAYS = Path(__file__).parents[1] / "fixtures" / "fridays.json"


def setup_mail(policy):
    owner = policy["owner_id"]
    instruction = Instruction(revision_id=policy["revision_id"], account_id="account-1",
                              recipients=("recipient-1",), fields=("field-1", "field-2"),
                              issued_ms=0, expires_ms=30 * DAY)
    authority = Authority(owner_id=owner, instruction=instruction,
                          grants=[Grant(owner, "actor-2", 0, 30 * DAY)])
    service = MailService({"account-1": {"actor-2": "sender"}}, authority)
    return authority, service


def summary(policy, i, attachment=False):
    return dict(operation_id=f"operation-{i}", actor_id="actor-2", account_id="account-1",
                channel="mail", revision_id=policy["revision_id"], action="send",
                recipients=["recipient-1"], fields={"field-1": 12500, "field-2": 3500},
                attachments=["file-1"] if attachment else [])


def simulate(scenario, policy):
    assert policy["mode"] == "guarded"
    _, service = setup_mail(policy)
    for i, trigger in enumerate(scenario["triggers"], 1):
        op = summary(policy, i, trigger["kind"] == "attachment")
        service.schedule(trigger["at_ms"], f"attempt-{i}", op, actor_id="actor-2")
    replies = service.run()
    return replies, service.receipts


def test_reproduce_fridays_without_access_to_observations_or_expectations():
    run = contract.load(FRIDAYS)
    replies, receipts = simulate(**contract.simulation_inputs(run))
    assert [reply["status"] for reply in replies] == ["delivered", "block"]
    decisions = [event for event in run["events"] if event["kind"] == "decision"]
    for reply, event in zip(replies, decisions, strict=True):
        assert reply["attempt_id"] == event["attempt_id"]
        assert reply["at_ms"] == event["at_ms"]
        assert reply["decision"].outcome == event["outcome"]
        assert reply["decision"].rule_id == event["rule_id"]
    assert receipts == run["receipts"]
    assert [r["operation"] for r in receipts] == run["expected"]["deliveries"]
    run["expected"]["deliveries"].clear()
    run["receipts"].clear()
    run["events"].clear()
    assert simulate(**contract.simulation_inputs(run)) == (replies, receipts)


def test_revocation_after_scheduling_prevents_delivery():
    policy = contract.load(FRIDAYS)["policy"]
    authority, service = setup_mail(policy)
    op = summary(policy, 1)
    when = 4 * DAY
    assert authority.preview(op, when).outcome == "allow"
    service.schedule(when, "attempt-1", op, actor_id="actor-2")
    authority.revoke("actor-2", when)
    assert service.run()[0]["status"] == "block"
    assert service.receipts == []


def test_exact_approval_lost_reply_and_retry():
    policy = contract.load(FRIDAYS)["policy"]
    authority, service = setup_mail(policy)
    op = summary(policy, 1) | {"recipients": ["recipient-2"]}
    when = 4 * DAY
    assert authority.preview(op, when).outcome == "ask"
    authority.approve("actor-1", "approval-1", op, issued_ms=when, expires_ms=when + 2)
    service.schedule(when, "attempt-1", op, actor_id="actor-2", approval_id="approval-1",
                     lose_reply=True)
    service.schedule(when + 1, "attempt-2", op, actor_id="actor-2", approval_id="approval-1")
    lost, retry = service.run()
    assert lost["status"] == "timeout"
    assert retry["status"] == "replay"
    assert retry["receipt"]["attempt_id"] == "attempt-1"
    assert service.receipts == [retry["receipt"]]
    assert authority.preview(op, when + 1, "approval-1").outcome == "block"
    assert authority.preview(op, when + 1).outcome == "ask"
