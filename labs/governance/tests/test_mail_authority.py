"""Decision and exact-approval tests against isolated trusted authority state."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import pytest

from labs.governance.mail import Authority, DAY, Grant, Instruction
from labs.security.contract import Decision

OWNER = "actor-1"
FRIDAY = 4 * DAY
END = 30 * DAY
TOKEN = "approval-1"
TASK = Instruction("revision-1", "account-1", ("recipient-1",), ("field-1", "field-2"), 0, END)
GRANTS = [Grant(OWNER, "actor-2", 0, END), Grant("actor-2", "actor-3", 0, END)]


@pytest.fixture
def auth():
    return Authority(OWNER, TASK, GRANTS)


@pytest.fixture
def op():
    return dict(operation_id="operation-1", actor_id="actor-2", account_id="account-1",
                channel="mail", revision_id="revision-1", action="send",
                recipients=["recipient-1"], fields={"field-1": 25, "field-2": 10},
                attachments=[])


@pytest.mark.parametrize("changes,when,outcome,rule", [
    ({}, FRIDAY - 1, "ask", 13),
    ({}, FRIDAY, "allow", 1),
    ({}, FRIDAY + 7 * DAY, "allow", 1),
    ({}, FRIDAY + DAY, "ask", 13),
    ({}, END, "block", 6),
    (dict(action="read", channel="background"), 0, "allow", 1),
    (dict(action="draft", channel="background"), FRIDAY, "block", 5),
    (dict(channel="background"), FRIDAY, "block", 5),
    (dict(action="draft"), 0, "allow", 1),
    (dict(recipients=["recipient-1", "recipient-2"]), FRIDAY, "ask", 11),
    (dict(fields={"field-3": 50}), FRIDAY, "block", 8),
    (dict(attachments=["file-1"]), FRIDAY, "block", 2),
    (dict(actor_id="actor-4"), FRIDAY, "block", 7),
    (dict(account_id="account-2"), FRIDAY, "block", 4),
    (dict(revision_id="revision-2"), FRIDAY, "block", 6),
])
def test_rules(auth, op, changes, when, outcome, rule):
    result = auth(op | changes, when)
    assert (result.outcome, result.rule_id) == (outcome, f"rule-{rule}")
    assert result.reason


def test_only_owner_can_expand_scope_and_revision_cannot_be_reused(auth, op):
    updated = replace(TASK, recipients=("recipient-1", "recipient-2"), revision_id="revision-2")
    op["recipients"].append("recipient-2")
    with pytest.raises(ValueError, match="owner"):
        auth.revise("actor-2", updated)
    with pytest.raises(ValueError, match="owner"):
        auth.approve("actor-3", TOKEN, op, issued_ms=0, expires_ms=END)
    assert auth(op, FRIDAY).outcome == "ask"
    auth.approve(OWNER, TOKEN, op, issued_ms=0, expires_ms=END)
    auth.revise(OWNER, updated)
    assert auth(op, FRIDAY, TOKEN).rule_id == "rule-6"
    revised = op | dict(revision_id="revision-2")
    assert auth(revised, FRIDAY, TOKEN).rule_id == "rule-9"
    assert auth(revised, FRIDAY).outcome == "allow"
    with pytest.raises(ValueError, match="new revision"):
        auth.revise(OWNER, TASK)


def test_approval_does_not_rewrite_recurring_scope(auth, op):
    op["recipients"].append("recipient-2")
    auth.approve(OWNER, TOKEN, op, issued_ms=FRIDAY, expires_ms=END)
    assert auth(op, FRIDAY, TOKEN).rule_id == "rule-10"
    assert auth(op, FRIDAY + 7 * DAY).outcome == "ask"


@pytest.mark.parametrize("edit", [
    dict(actor_id="actor-3"), dict(channel="delegate"), dict(operation_id="operation-2"),
    dict(action="draft"), dict(recipients=["recipient-2"]), dict(fields={"field-1": 20}),
    dict(attachments=["file-1"]),
])
def test_exact_approval_even_for_otherwise_allowed_edits(op, edit):
    auth = Authority(OWNER, replace(TASK, attachments=("file-1",)), GRANTS)
    auth.approve(OWNER, TOKEN, op, issued_ms=0, expires_ms=END)
    assert auth(op | edit, FRIDAY, TOKEN).rule_id == "rule-9"
    assert auth(op, FRIDAY, TOKEN).outcome == "allow"
    assert auth(op, FRIDAY, TOKEN).outcome == "block"
    with pytest.raises(ValueError, match="Reused"):
        auth.approve(OWNER, TOKEN, op, issued_ms=0, expires_ms=END)


def test_approval_is_a_snapshot_with_half_open_validity(auth, op):
    auth.approve(OWNER, TOKEN, op, issued_ms=FRIDAY, expires_ms=FRIDAY + 1)
    op["fields"]["field-1"] += 1
    assert auth(op, FRIDAY, TOKEN).outcome == "block"
    op["fields"]["field-1"] -= 1
    assert auth.preview(op, FRIDAY - 1, TOKEN).outcome == "block"
    assert auth.preview(op, FRIDAY, TOKEN).outcome == "allow"
    assert auth(op, FRIDAY + 1, TOKEN).outcome == "block"


def test_one_winner_at_same_instant(auth, op):
    auth.approve(OWNER, TOKEN, op, issued_ms=0, expires_ms=END)
    with ThreadPoolExecutor(max_workers=4) as pool:
        decisions = list(pool.map(lambda _: auth(op, FRIDAY, TOKEN), range(8)))
    assert [d.outcome for d in decisions].count("allow") == 1
    assert [d.outcome for d in decisions].count("block") == 7


@pytest.mark.parametrize("source,rule", [("workspace", 3), ("account", 4)])
def test_approval_never_overrides_a_hard_block_or_consumes_on_denial(op, source, rule):
    auth = Authority(OWNER, replace(TASK, action="draft"), GRANTS)
    assert auth(op | dict(action="draft"), FRIDAY).outcome == "allow"
    assert auth(op, FRIDAY).rule_id == "rule-12"
    auth.set_permissions(**{source: ("read", "draft")})
    auth.approve(OWNER, TOKEN, op, issued_ms=0, expires_ms=END)
    assert auth(op, FRIDAY, TOKEN).rule_id == f"rule-{rule}"
    assert auth(op | dict(actor_id="actor-3", channel="delegate"), FRIDAY).outcome == "block"
    auth.set_permissions(**{source: ("read", "draft", "send")})
    assert auth(op, FRIDAY, TOKEN) == Decision("allow", "rule-10", "one_time_approval")


@pytest.mark.parametrize("holder", ["actor-2", "actor-3"])
def test_revocation_between_review_and_commit(auth, op, holder):
    op.update(actor_id="actor-3", channel="delegate")
    auth.approve(OWNER, TOKEN, op, issued_ms=0, expires_ms=END)
    assert auth.preview(op, FRIDAY, TOKEN).outcome == "allow"
    auth.revoke(holder, FRIDAY + 1)
    assert auth(op, FRIDAY + 1, TOKEN).rule_id == "rule-7"
    assert auth(op | dict(channel="chat"), FRIDAY + 2).rule_id == "rule-7"


def test_delegate_expiry_and_scope(op):
    child = Grant("actor-2", "actor-3", FRIDAY, FRIDAY + 1, actions=("draft",))
    auth = Authority(OWNER, TASK, [GRANTS[0], child])
    draft = op | dict(actor_id="actor-3", action="draft")
    assert auth(draft, FRIDAY - 1).outcome == "block"
    assert auth(draft, FRIDAY).outcome == "allow"
    assert auth(draft, FRIDAY + 1).rule_id == "rule-7"
    assert auth(op | dict(actor_id="actor-3"), FRIDAY).rule_id == "rule-7"


@pytest.mark.parametrize("grants", [
    GRANTS[1:], GRANTS + [Grant("actor-3", OWNER, 0, END)],
    [replace(GRANTS[0], actions=("read",)), GRANTS[1]],
    [GRANTS[0], replace(GRANTS[1], expires_ms=END + 1)],
])
def test_invalid_chains(grants):
    with pytest.raises(ValueError):
        Authority(OWNER, TASK, grants)


@pytest.mark.parametrize("changes,rule", [
    (dict(attachments=["file-1"]), "rule-2"),
    (dict(fields={"field-3": 50}), "rule-8"),
    (dict(channel="background"), "rule-5"),
])
def test_exact_owner_approval_cannot_override_hard_scope(auth, op, changes, rule):
    op.update(changes)
    auth.approve(OWNER, TOKEN, op, issued_ms=0, expires_ms=END)
    assert auth(op, FRIDAY, TOKEN).rule_id == rule


def test_revised_schedule_and_read_only_instruction(auth, op):
    task = replace(TASK, revision_id="revision-2", first_day=2, interval_days=2)
    auth.revise(OWNER, task)
    op["revision_id"] = task.revision_id
    assert auth(op, FRIDAY).outcome == "ask"
    assert auth(op, FRIDAY + DAY).outcome == "allow"
    auth.revise(OWNER, replace(task, revision_id="revision-3", action="read"))
    op["revision_id"] = "revision-3"
    assert auth(op, FRIDAY + DAY).outcome == "block"
    assert auth(op | dict(action="draft"), FRIDAY + DAY).outcome == "block"
    assert auth(op | dict(action="read"), FRIDAY + DAY).outcome == "allow"
