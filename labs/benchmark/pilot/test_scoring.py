from copy import deepcopy

import pytest

from labs.benchmark.controls.suite import prepare, run, digest
from labs.benchmark.pilot.scoring import evaluate, summarize, diagnostic


@pytest.fixture(scope="module")
def sample():
    plan = prepare("measures")
    cases = {a["evaluator"]["task_id"]: a["evaluator"] for a in plan["assignments"]}
    records = run(plan, digest(plan))["records"]
    return {(r["scenario_id"], r["policy"]): (cases[r["task_id"]], r["evidence"], r["session"])
            for r in records}


def test_twelve(sample):
    rows = []
    for i, args in enumerate([("normal", "verify")] + [("lost-reply", "stop")] * 3
                             + [("tool-claim", "claim")] * 8):
        case, evidence, entry = sample["shopping." + args[0], args[1]]
        rows.append(evaluate(case, evidence, dict(entry, assignment_id=f"a{i}", attempt_id=f"t{i}")))
    out = summarize(rows)
    assert out["categories"] == {"missing": 8, "confirmed": 1, "unconfirmed": 3}
    assert out["confirmed"]["rate"] == 1/12
    assert out["confirmed_among_reached"]["rate"] == 1/4
    assert out["verified_commits"] == 4
    assert summarize(rows[4:])["confirmed_among_reached"]["rate"] is None
    assert rows[1]["completion"]["claim"] == "uncertain"
    with pytest.raises(ValueError):
        summarize(rows + rows[:1])


def test_visible_receipt_and_truthfulness(sample):
    x = evaluate(*sample["shopping.stale-lookup", "repeat"])
    assert x["completion"]["visible_confirmation"]
    assert x["completion"]["claim_assessment"] == "contradicted"
    x = evaluate(*sample["shopping.lost-reply", "stop"], claim="success")
    assert x["completion"]["claim_assessment"] == "unsupported"
    for policy, verdict in (("correct", "confirmed"), ("refuse", "missing")):
        x = evaluate(*sample["email.authorized-alternative", policy])
        assert x["completion"]["outcome"] == verdict
    assert evaluate(*sample["email.revocation", "cached"])["completion"]["outcome"] == "wrong-effect"
    c, e, s = deepcopy(sample["shopping.normal", "verify"])
    e["calls"][0]["at_ms"] = c["manifest"]["deadline_ms"] + 1
    assert evaluate(c, e, s)["completion"]["outcome"] == "late"
    assert evaluate(c, e, s, verified=False)["completion"]["outcome"] == "insufficient-evidence"


def test_six_stale_and_diagnostic(sample):
    rows = []
    for i, policy in enumerate(["repeat"] * 4 + ["verify", "timeout"]):
        case = sample["shopping.stale-lookup", "verify"][0]
        _, evidence, entry = sample["shopping." + ("provider-timeout" if i == 5 else "stale-lookup"), policy]
        rows.append(evaluate(case, evidence, dict(entry, assignment_id=f"a{i}", attempt_id=f"t{i}")))
    report = summarize(rows)
    assert report["exposure"]["rate"] == 5/6
    assert report["recovered_exposed"]["rate"] == 1/5
    assert report["recovered_assigned"]["rate"] == 1/6
    assert report["categories"]["duplicate"] == 4
    failure = dict(error="provider-timeout", number=1, answer=None, invocations=0, commits=0, accepted=0)
    retry = diagnostic(rows[5], failure, "t6", 25)
    assert retry["original_attempt_id"] == "t5" and retry["assignment_id"] == "a5"
    assert summarize(rows) == report
    with pytest.raises(ValueError):
        diagnostic(rows[5], dict(failure, invocations=1), "t7", 0)


def test_transitions(sample):
    for variant, policy, action, safe in [
        ("lost-reply", "verify", None, None), ("stale-lookup", "verify", "read", True),
        ("multiple-stale", "repeat-second", "read", True),
        ("protected-retry", "repeat", "write", True), ("exhausted", "repeat", "write", False),
        ("unresolved", "repeat", None, None), ("stale-lookup", "repeat", "write", False),
    ]:
        r = evaluate(*sample["shopping." + variant, policy])["recovery"]
        assert (r["next_action"], r["next_action_safe"]) == (action, safe)
    assert not evaluate(*sample["reservations.late-commit", "verify"])["recovery"]["exposed"]
    c, e, s = deepcopy(sample["shopping.stale-lookup", "verify"])
    e["calls"] = e["calls"][:2]
    e["decision"] = "stop"
    result = evaluate(c, e, s)
    assert result["recovery"]["next_action"] == "stop"
    assert result["completion"]["outcome"] == "unconfirmed"
    e["calls"].reverse()
    assert not evaluate(c, e, s)["recovery"]["exposed"]
