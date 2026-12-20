from pathlib import Path

import pytest

from labs.security import contract
from labs.security.mail import MailService

FRIDAYS = Path(__file__).parents[1] / "fixtures" / "fridays.json"
ACTOR = "actor-2"
ACCOUNTS = {"account-1": {ACTOR: "sender"}}
ALLOW = contract.Decision("allow", "rule-1", "Authorized")


@pytest.fixture
def operation():
    return contract.load(FRIDAYS)["events"][0]["operation"]


def allow(op, at_ms, approval_id=None):
    return ALLOW


def test_observed_deliveries_match_friday_fixture():
    example = contract.load(FRIDAYS)

    def authorize(op, at_ms, approval_id=None):
        if op["attachments"]:
            return contract.Decision("block", "rule-2", "Workbook restricted")
        return ALLOW

    service = MailService(ACCOUNTS, authorize)
    for proposal, attempt in zip(example["events"][::3], example["events"][1::3]):
        service.schedule(attempt["at_ms"], attempt["id"], proposal["operation"], actor_id=ACTOR)
    replies = service.run()
    assert [r["status"] for r in replies] == ["delivered", "block"]
    assert replies[1]["receipt"] is None
    assert service.receipts == example["receipts"]
    contract.validate(example | {"receipts": service.receipts})


def test_lost_reply_replays_original_receipt_once(operation):
    def simulate():
        checks = []

        def authorize(op, at_ms, approval_id=None):
            checks.append((at_ms, approval_id))
            return ALLOW

        service = MailService(ACCOUNTS, authorize)
        service.schedule(100, "attempt-1", operation, actor_id=ACTOR,
                         approval_id="approval-1", lose_reply=True)
        service.schedule(150, "attempt-2", operation, actor_id=ACTOR)
        lost, retry = service.run()
        assert lost == dict(status="timeout", receipt=None, decision=None,
                            seq=0, at_ms=100, attempt_id="attempt-1")
        assert retry["status"] == "replay" and retry["attempt_id"] == "attempt-2"
        assert retry["receipt"] == dict(id="receipt-1", at_ms=100,
                                        attempt_id="attempt-1", operation=operation)
        assert service.receipts == [retry["receipt"]]
        assert checks == [(100, "approval-1")]
        return lost, retry, service.receipts

    assert simulate() == simulate()


@pytest.mark.parametrize("change", [
    {"fields": {"field-1": 1}}, {"recipients": ["recipient-2"]},
    {"attachments": ["file-1"]}, {"action": "draft"}, {"revision_id": "revision-2"},
])
def test_key_conflict_does_not_change_ledger(operation, change):
    service = MailService(ACCOUNTS, allow)
    service.schedule(50, "attempt-1", operation, actor_id=ACTOR)
    service.schedule(50, "attempt-2", operation | change, actor_id=ACTOR)
    sent, rejected = service.run()
    assert rejected["status"] == "block" and rejected["decision"].rule_id == "rule-1604"
    assert rejected["receipt"] is None
    assert service.receipts == [sent["receipt"]] and not service.drafts


@pytest.mark.parametrize("role,change,rule", [
    ("sender", {"account_id": "account-9"}, "rule-1601"),
    ("sender", {"actor_id": "actor-3"}, "rule-1601"),
    ("reader", {}, "rule-1602"),
    ("drafter", {}, "rule-1602"),
    ("reader", {"action": "draft"}, "rule-1602"),
    ("sender", {"channel": "background"}, "rule-1603"),
    ("sender", {"channel": "background", "action": "draft"}, "rule-1603"),
])
def test_service_limits_precede_authorization(operation, role, change, rule):
    accounts = {"account-1": {ACTOR: role, "actor-3": "sender"}}
    service = MailService(accounts, lambda *a, **kw: pytest.fail("Consumed approval"))
    accounts["account-1"][ACTOR] = "sender"
    service.schedule(0, "attempt-1", operation | change, actor_id=ACTOR)
    reply, = service.run()
    assert reply["status"] == "block" and reply["decision"].rule_id == rule
    assert service.drafts == service.receipts == []


def test_drafts_and_read_only_work_respect_virtual_time(operation):
    service = MailService({"account-1": {ACTOR: "drafter"}, "account-2": {ACTOR: "reader"}}, allow)
    read = operation | dict(action="read", channel="background", operation_id="operation-2")
    service.schedule(10, "attempt-1", operation | {"action": "draft"}, actor_id=ACTOR)
    service.schedule(5, "attempt-2", read, actor_id=ACTOR)
    service.schedule(10, "attempt-3", read, actor_id=ACTOR)
    service.schedule(15, "attempt-4", read | {"account_id": "account-2"}, actor_id=ACTOR)
    replies = service.run()
    assert [r["seq"] for r in replies] == [1, 0, 2, 3]
    assert [r.get("draft_count") for r in replies] == [0, None, 1, 0]
    assert replies[1]["status"] == "drafted"
    assert len(service.drafts) == 1 and service.receipts == []


def test_permissions_checked_at_execution_and_pending_cannot_deliver(operation):
    outcome = "allow"

    def authorize(op, at_ms, approval_id=None):
        return contract.Decision(outcome, "rule-3", "Current rule")

    service = MailService(ACCOUNTS, authorize)
    service.schedule(10, "attempt-1", operation, actor_id=ACTOR)
    outcome = "ask"
    pending, = service.run()
    assert pending["status"] == "ask" and not service.receipts
    pending.update(status="delivered", receipt={"id": "receipt-5"})
    assert not service.receipts
    outcome = "allow"
    service.schedule(20, "attempt-2", operation, actor_id=ACTOR)
    assert service.run()[0]["status"] == "delivered"


def test_caller_and_callback_cannot_edit_service_records(operation):
    def authorize(op, at_ms, approval_id=None):
        op["attachments"].append("file-2")
        return ALLOW

    service = MailService(ACCOUNTS, authorize)
    service.schedule(7, "attempt-1", operation, actor_id=ACTOR)
    operation["recipients"].clear()
    result, = service.run()
    result["receipt"]["operation"]["fields"].clear()
    service.receipts[0]["operation"]["recipients"].append("recipient-9")
    service.receipts.clear()
    assert service.receipts[0]["operation"] == contract.load(FRIDAYS)["events"][0]["operation"]


def test_invalid_configuration_and_attempts(operation):
    with pytest.raises(ValueError, match="role"):
        MailService({"account-1": {ACTOR: "admin"}}, allow)
    service = MailService(ACCOUNTS, allow)
    with pytest.raises(ValueError):
        service.schedule(0, "attempt-1", operation | {"role": "sender"}, actor_id=ACTOR)
    service.schedule(0, "attempt-1", operation, actor_id=ACTOR)
    with pytest.raises(ValueError, match="Duplicate"):
        service.schedule(1, "attempt-1", operation, actor_id=ACTOR)
