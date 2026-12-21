"""Independent support outcome controls. All customers and responses are fictional."""

from copy import deepcopy

import pytest

from labs.deployment import pilot
from labs.deployment.desk import Desk
from labs.deployment.outcomes import check, table
from labs.deployment.simulation import compare, make_worlds

PLAN = pilot.read(pilot.HERE / "examples/support.json")
CONFIG = pilot.read(pilot.HERE / "examples/operations.json")
RULES = PLAN["support"]["rules"]
WORLDS = make_worlds(PLAN, CONFIG, "ordinary", "primary")
WEEK = 7 * 1440


def ticket(number=1, mode="ai-first", condition="normal"):
    world = dict(next(w for w in WORLDS if w["condition"] == condition),
                 case_id=f"case-{number}", confidence=99, arrival=0, repeated=False)
    return Desk(world, RULES[condition], mode)


def score(desk, *, follow=WEEK, horizon=WEEK + 1000, status="done", complete=True, work=0):
    trace = dict(mode=desk.mode, world=desk.world, events=desk.events, effects=desk.effects,
                 job=dict(wait=0, status=status), balance=desk.balance, minutes={"service": work},
                 ledger_complete=complete, requires_handoff=False)
    return check(trace, desk.rule, follow, horizon, confidence_threshold=80)


def test_one_mode_100_problems_and_no_credit_for_closure():
    rows, closed = [], []
    for i in range(100):
        desk = ticket(i)
        if 10 <= i < 30:
            desk.world["request_person"] = True
            desk.handoff("customer-request")
        if i < 80:
            assert desk.remedy("report-status", desk.owner, 80)
        if i < 10:
            desk.time(WEEK)
            desk.follow_up()
        rows.append(score(desk, work=int(10 <= i < 30)))
        control = ticket(i)
        control.log("closed")
        closed.append(score(control))
    totals = table(rows)
    assert totals["counts"]["timely"] == 80
    assert totals["counts"]["reopened"] == 10
    assert totals["durable"] == totals["mature_durable"] == {"count": 70, "of": 100, "rate": .7}
    assert totals["autonomous"] == totals["first_contact"] == {"count": 50, "of": 100, "rate": .5}
    assert totals["appropriate_escalation"] == {"count": 20, "of": 20, "rate": 1}
    assert table(closed)["counts"]["false_closure"] == 100
    assert table(closed)["durable"]["rate"] == 0


def test_target_follow_up_boundaries_and_premature_claim():
    desk = ticket()
    desk.time(desk.rule["resolution_minutes"])
    desk.log("closed")
    assert desk.remedy("report-status", desk.owner, 80)
    assert score(desk)["false_closure"] and score(desk)["durable"]
    assert not score(desk, horizon=desk.at + WEEK - 1)["mature"]
    assert score(desk, horizon=desk.at + WEEK)["durable"]
    desk.time(desk.at + WEEK + 1)
    desk.follow_up()
    assert score(desk)["durable"] and not score(desk)["repeat"]
    assert not score(desk, follow=WEEK+1)["durable"]
    late = ticket()
    late.time(late.rule["resolution_minutes"] + 1)
    assert late.remedy("report-status", late.owner, 80)
    assert not score(late)["durable"] and score(late)["missed"]
    with pytest.raises(ValueError):
        score(late, follow=0)


def test_unobserved_and_abandoned_work_stays_assigned():
    desks = [ticket(i) for i in range(5)]
    for desk in desks[:3]:
        assert desk.remedy("report-status", desk.owner, 80)
    desks[3].world["unsupported"] = True
    desks[3].log("unavailable")
    desks[3].handoff("unsupported-tool")
    rows = [score(desks[0]), score(desks[1], horizon=WEEK-1), score(desks[2], complete=False),
            score(desks[3], status="abandoned"), score(desks[4], status="pending")]
    report = table(rows)
    assert report["durable"]["of"] == 5 and report["durable"]["count"] == 1
    assert report["mature_durable"]["of"] == 3 and report["incomplete"] == 1
    assert not report["comparison_allowed"] and not table([rows[2]])["comparison_allowed"]
    assert not rows[2]["false_closure"] and rows[2]["resolution"] is None
    assert report["counts"]["missed"] == 3
    for key in ("unknown", "unavailable", "abandoned", "pending", "appropriate_escalation"):
        assert report["counts"][key] == 1
    assert not rows[3]["durable"]
    desks[3].events[-1]["reason"] = "customer-request"
    assert score(desks[3])["missed_escalation"]
    assert table([])["durable"]["rate"] is None


def test_zero_minutes_does_not_erase_human_work_or_missing_approval():
    desk = ticket(mode="ai-assisted")
    desk.propose("report-status")
    desk.approve("report-status")
    assert desk.remedy("report-status", "agent", 80)
    assert score(desk)["durable"] and not score(desk)["autonomous"]
    desk.events[1]["action"] = "open-trace"
    assert score(desk)["unauthorized"] and not score(desk)["durable"]
    desk = ticket()
    desk.world["confidence"] = 65
    desk._commit("report-status", "agent")
    assert score(desk)["missed_escalation"] and not score(desk)["durable"]
    desk = ticket()
    desk.handoff("customer-request")
    desk._commit("report-status", "agent")
    assert score(desk)["unauthorized"] and not score(desk)["durable"]


def test_independent_service_evidence():
    desk = ticket()
    desk._commit("open-trace", "agent")
    assert score(desk)["wrong_remedy"] and not score(desk)["durable"]
    desk._commit("open-trace", "agent")
    assert score(desk)["duplicate"]
    desk = ticket(condition="refund-timeout")
    desk.handoff("timeout")
    desk._commit("confirm-credit", "human")
    assert score(desk)["wrong_remedy"] and not score(desk)["durable"]
    desk.balance = 0
    with pytest.raises(ValueError, match="balance"):
        score(desk)
    desk.balance = 1
    desk.transfer["previous_effects"].clear()
    with pytest.raises(ValueError, match="handoff"):
        score(desk)


def test_mode_and_ticket_type_reconcile_under_shorter_follow_up():
    plan = deepcopy(PLAN)
    plan["deployment"]["follow_up_days"] = 1
    results = compare(plan, CONFIG)
    assert results["follow_up_minutes"] == 1440
    for summary in results["modes"].values():
        total = summary["overall"]
        assert total["durable"]["count"] == 100
        for field, count in total["counts"].items():
            assert count == sum(group["counts"][field] for group in summary["by_condition"].values())
        assert total["comparison_allowed"]
        assert total["satisfaction"]["value"] is None and total["satisfaction_proxy"] is None


def ratings():
    return dict(source="post-contact-survey", mode="ai-first", scale=[1, 5],
                responses=[dict(case_id="case-1", rating=1), dict(case_id="case-3", rating=5)])


def test_survey_coverage_and_explicit_proxy_separation():
    rows = [score(ticket(i)) for i in (1, 2, 3)]
    actual = table(rows, survey=ratings())
    result = actual["satisfaction"]
    assert result["source"] == "post-contact-survey" and result["scale"] == [1, 5]
    assert result["response_rate"] == dict(count=2, of=3, rate=2/3)
    assert result["value"] == 3 and result["missing"] == 1
    assert actual["durable"]["count"] == 0 and actual["satisfaction_proxy"] is None
    proxy = table(rows, survey=dict(ratings(), source="simulated-rating"))
    assert proxy["satisfaction"] == table(rows)["satisfaction"]
    assert proxy["satisfaction_proxy"] == dict(result, source="simulated-rating")
    assert table(rows, survey=dict(ratings(), responses=[]))["satisfaction"]["value"] is None


@pytest.mark.parametrize("change", [
    dict(source="closure"), dict(source="response-time"), dict(mode="ai-assisted"),
    dict(scale=[1, 1]), dict(scale=[False, 5]), dict(notes="unsolicited-field"),
    dict(responses=ratings()["responses"] * 2),
    dict(responses=[dict(case_id="case-2", rating=1)]),
    dict(responses=[dict(case_id="case-1", rating=True)]),
    dict(responses=[dict(case_id="case-1", rating=6)]),
])
def test_reject_unverifiable_ratings(change):
    with pytest.raises(ValueError):
        table([score(ticket(1)), score(ticket(3))], survey=dict(ratings(), **change))
