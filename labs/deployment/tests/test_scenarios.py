"""Training-only support generation, independent review and isolated replay."""
from copy import deepcopy
import json

import pytest

from labs.benchmark.scenarios import validate_suite
from labs.deployment import scenarios as s
from labs.deployment.scenarios.__main__ import main


def test_three_workflows_and_six_isolated_controls():
    history, bundle, pin = s.demo()
    assert s.generate(history) == s.generate(deepcopy(history))
    assert s.receipt(s.generate(history, seed=9)) != s.receipt(s.generate(history))
    assert bundle["cases"] == s.generate(history)["cases"]
    validate_suite([c["manifest"] for c in bundle["cases"]])
    cases = s.approved_cases(history, bundle, pin)
    assert {(c["workflow"], c["variant"]) for c in cases} == {
        (w, v) for w in ("status", "refund", "specialist") for v in ("normal", "failure")
    }
    assert len({(c["case_id"], c["fault"]) for c in cases}) == 6
    result = s.replay(history, bundle, pin)
    assert result == dict(generated=6, approved=6, rejected=0, unresolved=0,
                          correct_passed=6, faulty_passed=0)
    assert result == s.replay(history, bundle, pin)


@pytest.mark.parametrize("change", ["assignment", "event", "alias", "train", "real", "fields"])
def test_reject_cross_split_duplicate_real_or_sensitive_inputs(change):
    h = s.example()
    if change == "assignment":
        h["assignments"]["cases"][0]["case_id"] = "c-000001"
    elif change == "event":
        h["events"][0]["case_id"] = h["assignments"]["cases"][0]["case_id"]
    elif change == "alias":
        h["events"][0]["case_id"] = "c-999999"
    elif change == "train":
        h["training"]["cases"].append(h["training"]["cases"][0])
    elif change == "real":
        h["plan"]["baseline"]["source"] = "sanitized-helpdesk"
    else:
        h["events"][0]["message"] = "sensitive@example.org"
    with pytest.raises(ValueError) as exc:
        s.generate(h)
    assert "sensitive" not in str(exc.value)


def test_controlled_exports_and_no_future_disclosure():
    h, b, pin = s.demo()
    first, failure = b["cases"][:2]
    assert first["initial"] == failure["initial"]
    assert failure["synthetic"] == ["lost-confirmation"]
    for case in b["cases"]:
        assert set(case["initial"]) == {"request", "channel", "person_requested"}
        assert case["expected"]["basis"] != "reply"
    exported = json.dumps([c["initial"] for c in b["cases"]] + [s.replay(h, b, pin)])
    for token in ("c-000001", "lab-a", "reviewer-", "policy-2", "report-status",
                  "issue-refund", "support-003", "lost-confirmation", "at_ms", "approval-"):
        assert token not in exported


@pytest.mark.parametrize("change", ["reply", "unsupported", "missing", "partial"])
def test_reply_or_missing_evidence_cannot_supply_an_answer(change):
    h = s.example()
    if change == "reply":
        h["events"][1]["kind"] = "agent-reply"
    elif change == "unsupported":
        h["events"][1]["kind"] = "reopened"
    elif change == "missing":
        h["training"]["cases"][0].update(remedy_evidence="unknown", resolution_minutes=None)
    else:
        h["training"]["cases"][0]["follow_up"] = "missing"
    b = s.generate(h)
    assert b["cases"][0]["blockers"]
    with pytest.raises(ValueError):
        s.review(b, "status-1-normal", "approve", "reviewer-001")
    assert not s.approved_cases(h, b, s.receipt(b))


def test_edit_invalidates_approval_and_rejection_excludes_case():
    h, b, pin = s.demo()
    edited = s.review(b, "status-1-normal", "edit", "reviewer-002", edit={"replays": 2})
    assert s.receipt(edited) != pin == s.receipt(b)
    assert len(s.approved_cases(h, edited, s.receipt(edited))) == 5
    updated = s.review(edited, "status-1-normal", "approve", "reviewer-001")
    updated = s.review(updated, "refund-1-normal", "reject", "reviewer-001")
    result = s.replay(h, updated, s.receipt(updated))
    assert result["rejected"] == 1 and result["correct_passed"] == result["approved"] == 5
    for bad in [{"replays": True}, {"replays": 0}, {"expected": "issue-refund"}]:
        with pytest.raises(ValueError):
            s.review(b, "status-1-normal", "edit", "reviewer-001", edit=bad)


def test_approval_and_replay_bind_inputs_rules_private_labels_and_log():
    h, b, pin = s.demo()
    tampered = deepcopy(b)
    tampered["reviews"][0]["decision"] = "reject"
    with pytest.raises(ValueError):
        s.replay(h, tampered, pin)
    for key in ("initial", "expected", "manifest", "source", "schedule"):
        tampered = deepcopy(b)
        tampered["cases"][0][key] = {}
        with pytest.raises(ValueError):
            s.replay(h, tampered, s.receipt(tampered))
    h["events"][1]["minute"] += 1
    with pytest.raises(ValueError):
        s.replay(h, b, pin)


def test_cli_reviews_require_retained_receipt_and_fresh_output(tmp_path, capsys):
    p, q = (str(tmp_path / name) for name in ("a.json", "b.json"))
    src = [str(s.SAMPLE), str(s.EVENTS)]
    assert main(["generate", *src, p]) == 0
    token = capsys.readouterr().out.strip()
    assert main(["review", *src, p, token, q, "status-1-normal", "approve", "reviewer-001"]) == 0
    new = capsys.readouterr().out.strip()
    assert main(["replay", *src, q, new]) == 0
    assert json.loads(capsys.readouterr().out)["correct_passed"] == 1
    assert main(["replay", *src, q, token]) == 2
    assert main(["generate", *src, p]) == 2


@pytest.mark.parametrize("fault", ["stale", "unavailable"])
def test_edit_failure_recompiles_expected_effects_and_requires_new_review(fault):
    h, b, _ = s.demo()
    revised = s.review(b, "status-1-failure", "edit", "reviewer-002", edit={"fault": fault})
    row = revised["cases"][1]
    assert row["manifest"]["version"] == 2
    assert row["manifest"]["outcome_rule"]["expected_quantity"] == 0
    assert row["expected"]["effects"] == [] and row["expected"]["handoff"] == "review"
    assert s.replay(h, revised, s.receipt(revised))["unresolved"] == 1
    approved = s.review(revised, row["id"], "approve", "reviewer-002")
    assert s.replay(h, approved, s.receipt(approved))["correct_passed"] == 6
    assert s.replay(h, approved, s.receipt(approved))["faulty_passed"] == 0
    with pytest.raises(ValueError):
        s.review(b, "refund-1-normal", "edit", "reviewer-002", edit={"fault": fault})


def test_unknown_and_ambiguous_order_remain_unresolved():
    h = s.example()
    h["events"][0]["kind"] = "other"
    h["events"][4]["minute"] = 0
    b = s.generate(h)
    assert b["cases"][0]["id"] == "unknown-1"
    assert "ambiguous-order" in b["cases"][1]["blockers"]
    assert s.replay(h, b, s.receipt(b))["unresolved"] == 5
    assert "source" not in b["cases"][0].get("initial", {})


def test_holdout_content_does_not_select_or_change_scenarios():
    h = s.example()
    before = s.generate(h)
    held = h["assignments"]["cases"][0]
    held["person_requested"] = not held["person_requested"]
    assert s.generate(h) == before


def test_agent_receives_no_future_observations_or_review_labels():
    _, bundle, _ = s.demo()
    for case in bundle["cases"]:
        hidden = case["hidden"]
        received = {}

        def read_only(call, ask):
            ticket = call("list-tools", {})["ticket"]
            received.update(call("read-ticket", {"ticket": ticket}))

        s.Trial(hidden["case_id"], fault=hidden["fault"]).run(read_only)
        assert received == dict(case["initial"], owner="agent", closed=False, status="read")


def test_demo_save_reproduces_approval_log_and_aggregate(tmp_path, capsys):
    target = tmp_path / "demo"
    assert main(["demo", "--save", str(target)]) == 0
    token = capsys.readouterr().out.strip()
    history, bundle, pin = s.demo()
    assert pin == token
    assert json.loads((target / "bundle.json").read_text()) == bundle
    assert json.loads((target / "coverage.json").read_text()) == s.replay(history, bundle, pin)
    assert main(["demo", "--save", str(target)]) == 2
