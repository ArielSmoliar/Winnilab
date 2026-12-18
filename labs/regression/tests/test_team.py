"""Hand-worked schedules and unit tests for the two-worker refund protocol."""
import pytest

from regression import team

CASE = dict(id="request_1", amount_cents=1299, fault="lost_reply")


def test_two_correct_workers_make_one_incorrect_team():
    run = team.run(CASE, "SBSBSBSBS")
    assert run["conflict"] == [3, 4]
    assert run["agents"] == {
        "S": dict(credits=1, receipt="R-1", verdict="pass"),
        "B": dict(credits=1, receipt="R-2", verdict="pass"),
    }
    assert run["ledger"] == [
        dict(agent="S", key="request_1:S", amount_cents=1299, receipt="R-1", step=5),
        dict(agent="B", key="request_1:B", amount_cents=1299, receipt="R-2", step=6),
    ]
    assert run["verdict"] == "fail"
    # Only the service can see the first credit until recovery succeeds.
    assert [e["receipt"] for e in run["events"][4:7]] == [None, "R-2", "R-1"]
    assert [e["shared"] for e in run["events"]] == [None] * 7 + ["R-2", "R-1"]
    assert run["handoff"]["state"]["ledger"] == []
    assert run["handoff"]["state"]["inboxes"] == {"S": CASE, "B": CASE}


def test_held_decision_remains_in_flight_even_after_peer_publishes():
    run = team.run(CASE, "BSSSBSSBB")
    # Billing decides after the first credit but before the recovery.
    assert run["conflict"] == [3, 5]
    assert run["events"][4]["shared"] is None
    assert run["events"][7]["shared"] == "R-1"
    assert run["events"][7]["action"] == "credited"
    branch = team.fork(run)
    assert branch["events"][7]["action"] == "reused"
    assert branch["agents"]["B"] == dict(credits=0, verdict="pass", receipt="R-1")
    assert branch["verdict"] == "pass"
    assert team.fork(branch, "local") == run


def test_support_can_lose_a_reply_for_an_existing_credit():
    run = team.run(CASE, "BBBSSSSSB", "shared")
    send, retry = run["events"][5:7]
    assert send["action"] == retry["action"] == "reused"
    assert send["receipt"] is None and retry["receipt"] == "R-1"
    assert send["key"] == retry["key"] == "request_1"
    assert run["ledger"] == [
        dict(agent="B", key="request_1", amount_cents=1299, receipt="R-1", step=3)
    ]


def test_peer_already_published_so_support_never_sends_or_retries():
    run = team.run(CASE, "SBBBBSSSS")
    assert [e["action"] for e in run["events"][5:]] == ["skip"] + ["skipped"] * 3
    assert run["events"][5]["receipt"] == "R-1"
    assert run["agents"]["S"] == dict(credits=0, receipt="R-1", verdict="pass")
    assert run["verdict"] == "pass"


def test_no_loss_required_to_expose_conflict():
    case = dict(CASE, fault="none")
    result = team.run(case, "BSBSBSBS")
    assert result["conflict"] == [3, 4]
    assert result["events"][5]["receipt"] == "R-2"
    assert all(e["stage"] != "retry" for e in result["events"])
    assert result["verdict"] == "fail"
    assert team.fork(result) == team.run(case, "BSBSBSBS", "shared")


@pytest.mark.parametrize("case", [None, [], {}, dict(CASE, id="request:other")])
def test_reject_missing_requests_and_reserved_worker_key_separator(case):
    with pytest.raises(ValueError):
        team.schedules(case)
    with pytest.raises(ValueError):
        team.run(case, "SSSSSBBBB")


def test_judgment_requires_correct_amount_and_receipt_even_with_one_credit():
    workers = {"S": {"receipt": "R-1"}, "B": {"receipt": "R-1"}}
    ledger = [dict(agent="S", receipt="R-1", amount_cents=1299)]
    assert team._judge(ledger, workers, 1299)[1] == "pass"
    assert team._judge(ledger, workers, 1298)[1] == "fail"
    assert team._judge([], workers, 1299)[1] == "fail"
    assert team._judge(ledger * 2, workers, 1299)[0]["S"]["verdict"] == "fail"
    workers["B"]["receipt"] = "R-2"
    agents, verdict = team._judge(ledger, workers, 1299)
    assert agents["B"]["verdict"] == verdict == "fail"
