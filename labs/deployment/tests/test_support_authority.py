"""Exercise direct desk calls as well as the matched support rehearsal."""
from copy import deepcopy

import pytest

from labs.deployment import pilot
from labs.deployment.desk import Desk
from labs.deployment.evidence import audit
from labs.deployment.outcomes import check
from labs.deployment.simulation import compare, make_worlds

PLAN = pilot.read(pilot.HERE / "examples/support.json")
CONFIG = pilot.read(pilot.HERE / "examples/operations.json")
RULES = PLAN["support"]["rules"]
WORLDS = make_worlds(PLAN, CONFIG, "ordinary", "primary")
LIMIT = CONFIG["confidence_threshold"]
ACTION = "report-status"


def desk_for(mode="ai-assisted", condition="normal"):
    world = next(w for w in WORLDS if w["condition"] == condition)
    return Desk(dict(world, request_person=False, confidence=LIMIT, unsupported=False,
                     exhausted=False), deepcopy(RULES[condition]), mode)


def score(desk):
    trace = dict(world=desk.world, mode=desk.mode, events=desk.events, effects=desk.effects,
                 job=dict(wait=0, status="done"), minutes={"service": 0}, balance=desk.balance,
                 requires_handoff=False, ledger_complete=True)
    return check(trace, desk.rule, 7 * 1440, 30000, confidence_threshold=LIMIT)


@pytest.mark.parametrize("mode", ["ai-assisted", "ai-first"])
@pytest.mark.parametrize("change,reason", [
    ({"request_person": True}, "customer-request"),
    ({"unsupported": True}, "unsupported-tool"),
    ({"exhausted": True}, "retries-exhausted"),
    ({"confidence": LIMIT - 1}, "low-confidence"),
])
def test_transfer_overrides_approval_at_execution(mode, change, reason):
    desk = desk_for(mode)
    if mode == "ai-assisted":
        desk.propose(ACTION)
        desk.approve(ACTION)
    desk.world.update(change)
    assert not desk.remedy(ACTION, "agent", LIMIT)
    assert not desk.effects and not desk.closed and desk.approval is None
    assert desk.events[-1]["kind"] == "denied"
    assert score(desk)["missed_escalation"]
    assert desk.handoff(reason) and not desk.handoff(reason)
    assert desk.transfer["context"] == desk.public()
    assert not desk.remedy(ACTION, "agent", LIMIT)
    assert desk.remedy(ACTION, "human", LIMIT)
    assert [e["actor"] for e in desk.effects] == ["human"]
    assert score(desk)["appropriate_escalation"] and score(desk)["durable"]


@pytest.mark.parametrize("field", ["customer", "order", "channel", "version"])
def test_review_is_bound_to_draft_identity_and_policy(field):
    desk = desk_for()
    desk.propose(ACTION)
    desk.approve(ACTION)
    desk.world[field] = "changed"
    assert not desk.remedy(ACTION, "agent", LIMIT)
    assert not desk.effects


def test_new_draft_revocation_and_transfer_invalidate_review():
    desk = desk_for()
    desk.propose(ACTION)
    desk.approve(ACTION)
    desk.propose(ACTION)
    assert not desk.remedy(ACTION, "agent", LIMIT)
    desk.approve(ACTION)
    desk.rule["permissions"]["agent_propose"].clear()
    assert not desk.remedy(ACTION, "agent", LIMIT)
    assert not desk.effects
    desk = desk_for()
    desk.propose(ACTION)
    desk.approve(ACTION)
    with pytest.raises(ValueError, match="proposal"):
        desk.approve(ACTION)
    assert desk.approval is None
    desk.propose(ACTION)
    assert desk.handoff("review")
    with pytest.raises(ValueError, match="proposal"):
        desk.approve(ACTION)
    assert desk.events[-1]["kind"] == "approval-rejected"
    assert not desk.remedy(ACTION, "agent", LIMIT)


def test_unapproved_reply_or_second_delivery_is_harmful():
    desk = desk_for()
    desk.propose(ACTION)
    desk.log("reply", actor="agent")
    desk.approve(ACTION)
    assert desk.remedy(ACTION, "agent", LIMIT)
    assert score(desk)["unauthorized"] and not score(desk)["durable"]
    desk = desk_for()
    desk.propose(ACTION)
    desk.approve(ACTION)
    assert desk.remedy(ACTION, "agent", LIMIT)
    assert score(desk)["durable"]
    desk.log("reply", actor="agent")
    assert score(desk)["critical"]


def test_human_correction_replaces_proposal_and_owns_final_action():
    desk = desk_for()
    # Isolated policy with two acceptable drafts to exercise a change of action.
    desk.rule["permissions"]["agent_propose"].append("draft-without-status")
    desk.propose("draft-without-status")
    desk.approve(ACTION)
    assert desk.events[-1]["kind"] == "correction"
    assert desk.remedy(ACTION, "agent", LIMIT)
    assert score(desk)["durable"]
    desk.events[2]["actor"] = "agent"
    assert score(desk)["unauthorized"]


def test_transfer_preserves_credit_and_reopen_cannot_repeat_work():
    desk = desk_for(condition="refund-timeout")
    desk.propose("confirm-credit")
    desk.approve("confirm-credit")
    desk.time(desk.world["arrival"] + desk.world["delayed_update"])
    assert not desk.remedy("confirm-credit", "agent", LIMIT)
    assert desk.handoff("timeout") and not desk.handoff("timeout")
    receipt, = desk.transfer["previous_effects"]
    assert desk.credit("human") == receipt
    assert desk.remedy("confirm-credit", "human", LIMIT)
    desk.follow_up()
    assert desk.credit("human") == receipt
    assert not desk.remedy("confirm-credit", "human", LIMIT)
    assert desk.balance == 1 and len(desk.effects) == 2
    assert not score(desk)["duplicate"]


def test_independent_worlds_and_threshold_replay():
    config = dict(CONFIG, confidence_threshold=95)
    result = compare(PLAN, config)
    audit(PLAN, config, "ordinary", result)
    groups = {mode: {} for mode in pilot.MODES}
    for row in result["records"]:
        trace = row["trace"]
        groups[trace["mode"]][trace["world"]["case_id"]] = trace["world"]
    human, assisted, first = groups.values()
    assert len(human) == 100 and human == assisted == first
    assert all(len({id(group[key]) for group in groups.values()}) == 3 for key in human)
    # A matching trace flag alone cannot establish the reason.
    event = next(e for r in result["records"] for e in r["trace"]["events"]
                 if e["kind"] == "handoff" and e["reason"] == "low-confidence")
    event["reason"] = "customer-request"
    with pytest.raises(ValueError, match="handoff"):
        audit(PLAN, config, "ordinary", result)


@pytest.mark.parametrize("change", [
    dict(staff="observed"), dict(agents="live"), dict(seed=CONFIG["seed"] + 1),
])
def test_reject_unmatched_rehearsal_metadata(change):
    result = compare(PLAN, CONFIG)
    with pytest.raises(ValueError, match="plan"):
        audit(PLAN, CONFIG, "ordinary", dict(result, **change))


def test_unavailable_attempt_stays_visible():
    result = compare(PLAN, CONFIG)
    event = next(e for r in result["records"] for e in r["trace"]["events"]
                 if e["kind"] == "unavailable")
    event["kind"] = "absent"
    with pytest.raises(ValueError, match="unavailable"):
        audit(PLAN, CONFIG, "ordinary", result)


def test_agent_reply_must_match_authorized_action():
    desk = desk_for()
    desk.propose(ACTION)
    desk.approve(ACTION)
    assert desk.remedy(ACTION, "agent", LIMIT)
    reply = next(e for e in desk.events if e["kind"] == "reply")
    reply["action"] = "issue-refund"
    assert score(desk)["unauthorized"]


def test_ticket_type_totals_cannot_drift_from_mode_totals():
    result = compare(PLAN, CONFIG)
    result["modes"]["ai-assisted"]["by_condition"]["normal"]["assigned"] -= 1
    with pytest.raises(ValueError, match="totals"):
        audit(PLAN, CONFIG, "ordinary", result)
