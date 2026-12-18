"""Independent M14.1 checks using slot arithmetic, outside the scheduler and CLI."""
from copy import deepcopy
from hashlib import sha256
from itertools import product
import json

import pytest

from regression import team
from winnilab.bundle import canonical
from winnilab.engine import Scheduler


CASE = dict(id="rebate-7", amount_cents=733, fault="lost_reply")


def orders(length):
    # Exhaust the binary strings. Four billing turns leave 4 or 5 support turns.
    return {"".join(bits) for bits in product("SB", repeat=length) if bits.count("B") == 4}


def assert_outcome(report, case, schedule, policy):
    """Determine overlap, winning writers and receipt visibility directly by index."""
    assert (report["case"], report["schedule"], report["policy"]) == (case, schedule, policy)
    handoff = report["handoff"]
    assert handoff["state"]["inboxes"] == {"S": case, "B": case}
    assert handoff["state"]["shared"] is None and handoff["state"]["ledger"] == []
    assert len(handoff["queue"]) == len(schedule)
    slots = {a: [i for i, turn in enumerate(schedule, 1) if turn == a] for a in "SB"}
    decide = {a: s[1] for a, s in slots.items()}
    send = {a: s[2] for a, s in slots.items()}
    publish = {a: s[-1] for a, s in slots.items()}
    # If the later decision precedes the earliest publication, both issue.
    overlap = max(decide.values()) < min(publish.values())
    duplicate = overlap and policy == "local"
    writers = sorted("SB", key=send.get)
    issuers = set(writers if overlap else writers[:1])
    owners = writers if duplicate else writers[:1]
    keys = {a: case["id"] + (":" + a if policy == "local" else "") for a in "SB"}
    receipts = {a: "R-2" if duplicate and a == writers[1] else "R-1" for a in "SB"}

    assert report["conflict"] == (sorted(decide.values()) if duplicate else None)
    assert report["verdict"] == ("fail" if duplicate else "pass")
    assert len(report["ledger"]) == len(owners)
    for row, owner in zip(report["ledger"], owners):
        assert row["agent"] == owner
        assert row["key"] == keys[owner]
        assert row["amount_cents"] == case["amount_cents"]
        assert row["receipt"] == receipts[owner]
        assert row["step"] == send[owner]
    for a in "SB":
        agent = report["agents"][a]
        assert agent["verdict"] == "pass"
        assert type(agent["credits"]) is int and agent["credits"] == int(a in owners)
        assert agent["receipt"] == receipts[a]

    assert len(report["events"]) == len(schedule)
    for i, event in enumerate(report["events"], 1):
        a = schedule[i - 1]
        assert (event["step"], event["agent"]) == (i, a)
        published = [agent for agent in issuers if publish[agent] <= i]
        visible = receipts[max(published, key=publish.get)] if published else None
        assert event["shared"] == visible
        if i == slots[a][0]:
            stage, action = "deliver", "delivered"
        elif i == decide[a]:
            stage, action = "decide", "issue" if a in issuers else "skip"
            if a not in issuers:
                assert event["receipt"] == visible == "R-1"
        elif i == send[a]:
            stage, action = "send", "credited" if a in owners else "reused"
            if a in issuers:
                assert event["key"] == keys[a]
                lost = a == "S" and case["fault"] == "lost_reply"
                assert event["receipt"] == (None if lost else receipts[a])
        elif i == publish[a]:
            stage, action = "publish", "published"
            if a in issuers:
                assert event["receipt"] == receipts[a]
        else:
            assert a == "S" and case["fault"] == "lost_reply"
            stage, action = "retry", "reused"
            if a in issuers:
                assert event["key"] == keys[a] and event["receipt"] == receipts[a]
        if a not in issuers and i > decide[a]:
            action = "skipped"
        assert (event["stage"], event["action"]) == (stage, action)
        assert event["key"] == (keys[a] if a in issuers and i >= decide[a] else None)
        job = handoff["queue"][i - 1]
        assert (job["component"], job["operation"]) == (a, stage)


@pytest.mark.parametrize("fault,turns,duplicates", [("none", 8, 60), ("lost_reply", 9, 115)])
def test_entire_schedule_space_matches_independent_oracle(fault, turns, duplicates):
    case = dict(CASE, fault=fault)
    actual = list(team.schedules(case))
    expected = orders(turns)
    assert len(actual) == len(expected) and set(actual) == expected
    failures = 0
    for schedule in sorted(expected):
        parent = team.run(case, schedule)
        assert_outcome(parent, case, schedule, "local")
        failures += parent["verdict"] == "fail"
        before = canonical(parent)
        branch = team.fork(json.loads(before), "shared")
        assert_outcome(branch, case, schedule, "shared")
        assert branch["handoff"] == parent["handoff"]
        assert canonical(branch) == canonical(team.run(case, schedule, "shared"))
        assert canonical(team.verify(branch)) == canonical(branch)
        assert canonical(parent) == before
    assert failures == duplicates


@pytest.mark.parametrize("amount", [1, 1_000_000])
def test_real_handoff_restore_and_detached_branches(amount, monkeypatch):
    # S decides first, but B writes first. S loses its reply to a reused key.
    case = dict(CASE, amount_cents=amount, id="x" * 64)
    parent = team.run(case, "SSBBBSSBS")
    before = canonical(parent)
    restored = []
    original = Scheduler.restore

    def restore(checkpoint):
        restored.append(deepcopy(checkpoint))
        return original(checkpoint)

    monkeypatch.setattr(Scheduler, "restore", staticmethod(restore))
    branch = team.fork(parent)
    assert parent["handoff"] in restored
    assert_outcome(branch, case, "SSBBBSSBS", "shared")
    assert canonical(team.fork(parent, "local")) == before
    assert canonical(team.fork(branch, "local")) == before
    branch["case"].clear()
    branch["handoff"]["queue"].clear()
    branch["events"][0].clear()
    branch["ledger"].clear()
    assert canonical(parent) == before and case == parent["case"]


@pytest.mark.parametrize("path,value", [
    (("handoff", "event"), True),
    (("handoff", "state", "inboxes", "B", "id"), "other-refund"),
    (("handoff", "queue", 0, "attempt"), "1"),
    (("handoff", "state", "ledger"), [{"receipt": "R-0"}]),
    (("events", 0, "step"), True),
    (("events", 4, "receipt"), "R-1"),
    (("conflict",), [1, 2]),
    (("ledger", 1, "amount_cents"), 732),
    (("agents", "B", "credits"), True),
    (("verdict",), "pass"),
    (("policy",), "shared"),
    (("schedule",), "SSSSSBBBB"),
    (("loader",), "module:run"),
])
def test_rehashed_fabrications_cannot_seed_forks(path, value):
    report = team.run(dict(CASE), "SBSBSBSBS")
    target = report
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    old = report.pop("digest")
    report["digest"] = sha256(canonical(report)).hexdigest()
    assert report["digest"] != old
    with pytest.raises(ValueError):
        team.verify(report)
    with pytest.raises(ValueError):
        team.fork(report)


@pytest.mark.parametrize("override", [
    dict(id=""), dict(id="x" * 65), dict(id="é"), dict(id="x\n"), dict(id="../file"),
    dict(amount_cents=True), dict(amount_cents=1.0), dict(amount_cents=0),
    dict(amount_cents=1_000_001), dict(fault="drop"), dict(fault=[]), dict(target="a:b"),
])
def test_reject_bad_cases_in_execution_and_enumeration(override):
    case = CASE | override
    with pytest.raises(ValueError):
        list(team.schedules(case))
    with pytest.raises(ValueError):
        team.run(case, "SBSBSBSBS")


@pytest.mark.parametrize("schedule", [
    "", None, ["S", "B"], "SSSSBBBB", "SSSSBBBBB", "SSSSSBBBBX", "SSSSSBBBB\n",
    "ＳSSSSBBBB", "S" * 100_000,
], ids=["empty", "null", "array", "short", "counts", "long", "newline", "unicode", "oversized"])
def test_schedule_must_cover_exactly_the_pending_turns(schedule):
    with pytest.raises(ValueError):
        team.run(dict(CASE), schedule)


@pytest.mark.parametrize("policy", [None, "shared ", "LOCAL", "path:handler", {}])
def test_policy_is_data_and_must_be_known(policy):
    report = team.run(dict(CASE), "SBSBSBSBS")
    with pytest.raises(ValueError):
        team.run(dict(CASE), report["schedule"], policy)
    with pytest.raises(ValueError):
        team.fork(report, policy)
