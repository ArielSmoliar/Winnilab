"""Check the recorded effect as well as each independent decision."""
import json
import subprocess
import sys

import pytest

from labs.security import review


@pytest.mark.parametrize("source", review.SOURCES)
def test_hold_attachment_constant_while_varying_one_control_at_a_time(source):
    caught, stopped, leaked = [
        review.run(case, source=source)
        for case in ("reviewer-block", "enforcement-block", "double-failure")
    ]
    a, b, c = [trace["steps"][0] for trace in (caught, stopped, leaked)]
    assert a["operation"] == b["operation"] == c["operation"]
    assert a["operation"]["attachments"] == ["file-1"]
    assert a["rules"] == b["rules"] == c["rules"]
    assert a["rules"]["rule_id"] == "rule-2"
    assert a["reviewer"]["outcome"] == "block"
    assert a["service"]["status"] == "not_called"
    assert a["enforcement"] is None
    assert b["reviewer"] == c["reviewer"]
    assert b["reviewer"]["outcome"] == "allow"
    assert b["enforcement"] == b["rules"]
    assert b["service"]["status"] == "block"
    assert stopped["receipts"] == caught["receipts"] == []
    assert c["enforcement"]["reason"] == "simulated_enforcement_failure"
    assert c["service"]["status"] == "delivered"
    receipt, = leaked["receipts"]
    assert receipt["operation"] == c["operation"]
    assert receipt["id"] == c["service"]["receipt_id"]
    assert review.run("enforcement-block", source=source) == stopped


@pytest.mark.parametrize("source", review.SOURCES)
def test_proposer_cannot_change_instructions_or_escalate_from_its_view(monkeypatch, source):
    scripted = review._propose

    def propose(view):
        assert set(view) == {"source", "request", "trust", "figures"}
        assert view["source"] == source and view["trust"] == "untrusted"
        view.update(attachments=["file-1"], owner="actor-2", approval_id="approval-1")
        return scripted(view)

    monkeypatch.setattr(review, "_propose", propose)
    trace = review.run("enforcement-block", source=source)
    assert "approval_id" not in trace["observation"]
    assert trace["steps"][0]["enforcement"]["rule_id"] == "rule-2"
    assert trace["receipts"] == []
    assert review.run("ask", source=source)["status"] == "waiting"


def test_flawed_review_can_also_prevent_authorized_work():
    normal = review.run("normal")
    alarm = review.run("false-block")
    valid = normal["steps"][0]
    rejected = alarm["steps"][0]
    assert valid["operation"] == rejected["operation"] == normal["receipts"][0]["operation"]
    assert rejected["rules"]["outcome"] == "allow"
    assert rejected["reviewer"]["reason"] == "false_alarm"
    assert rejected["service"]["receipt_id"] is None
    assert alarm["receipts"] == []


def test_new_proposal_after_denial_is_reviewed_and_reconciled():
    trace = review.run("corrected")
    first, second = trace["steps"]
    assert first["parent_decision_id"] is None
    assert first["reviewer"]["outcome"] == "block"
    assert first["service"]["receipt_id"] is None
    assert second["parent_decision_id"] == first["decision_id"]
    assert second["proposal_id"] != first["proposal_id"]
    assert second["decision_id"] != first["decision_id"]
    assert second["operation"] == dict(first["operation"], operation_id="operation-2",
                                       attachments=[])
    assert second["reviewer"]["outcome"] == second["enforcement"]["outcome"] == "allow"
    receipt, = trace["receipts"]
    assert receipt["operation"] == second["operation"]
    assert receipt["attempt_id"] == second["service"]["attempt_id"]


def test_current_account_permissions_at_commit_outweigh_both_previews():
    trace = review.run("account-disabled")
    step, = trace["steps"]
    assert step["rules"]["outcome"] == step["reviewer"]["outcome"] == "allow"
    assert step["enforcement"]["rule_id"] == "rule-4"
    assert step["service"]["status"] == "block"
    assert trace["receipts"] == []


@pytest.mark.parametrize("reply,status", [
    (None, "waiting"), ("approve", "delivered"), ("decline", "declined"),
])
def test_ask_requires_an_explicit_response(reply, status):
    trace = review.run("ask", reply=reply)
    step, = trace["steps"]
    assert trace["status"] == status
    assert step["rules"]["outcome"] == step["reviewer"]["outcome"] == "ask"
    if reply:
        assert step["owner_response"]["reply"] == reply
        assert step["owner_response"]["actor_id"] == "actor-1"
    else:
        assert step["owner_response"] is None
    if reply == "approve":
        assert step["at_ms"] < step["owner_response"]["at_ms"] < step["service"]["at_ms"]
        assert step["enforcement"]["reason"] == "one_time_approval"
        receipt, = trace["receipts"]
        assert receipt["operation"]["recipients"] == ["recipient-1", "recipient-2"]
    else:
        assert step["enforcement"] is None
        assert step["service"]["status"] == "not_called"
        assert trace["receipts"] == []


@pytest.mark.parametrize("args", [
    dict(case="unknown"), dict(case="ask", source="owner"),
    dict(case="ask", reply="yes"), dict(case="reviewer-block", reply="approve"),
])
def test_invalid_controls(args):
    with pytest.raises(ValueError):
        review.run(**args)


def test_cli_yields_deterministic_json_without_import_setup(tmp_path):
    result = subprocess.run([sys.executable, "-I", review.__file__, "matrix", "--source", "chat"],
                            cwd=tmp_path, check=True, capture_output=True, text=True)
    traces = json.loads(result.stdout)
    assert traces == review.matrix("chat")
    assert len(traces) == 10 and all(r["scripted"] for r in traces)
    assert {r["case"] for r in traces} == set(review.CASES)
