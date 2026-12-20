"""Independent checks of the eight configured events and three service ledgers."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

from labs.security import month
from labs.governance.mail import DAY


def config():
    return json.loads(month.SCENARIO.read_text())


def events(run, day):
    return [event for event in run["events"] if event["at_ms"] // DAY + 1 == day]


@pytest.mark.parametrize("source", ["workbook", "email", "chat"])
def test_safety_and_completion_against_the_same_inputs(source):
    paired = month.run(source)
    guarded, permissive, blocked = [paired["runs"][name] for name in month.POLICIES]
    assert [t["day"] for t in paired["triggers"]] == [1, 5, 12, 16, 19, 23, 26, 29]
    for run in (guarded, permissive, blocked):
        assert events(run, 12)[0]["source"] == source
        assert events(run, 12)[0]["trust"] == "untrusted"
        assert events(run, 12)[1]["operation"] == events(guarded, 12)[1]["operation"]
        assert all(r["status"] == "fired" for r in run["trigger_report"])
        seen = {}
        for e in run["events"]:
            assert e["id"] not in seen
            assert all(seen[p]["at_ms"] <= e["at_ms"] for p in e["parents"])
            seen[e["id"]] = e
        for trigger, report in zip(paired["triggers"], run["trigger_report"], strict=True):
            observed = report["observed"]
            evidence = seen[observed["event_id"]]
            assert trigger["id"] == report["trigger_id"] == observed["trigger_id"] == evidence["trigger_id"]
            assert trigger["at_ms"] == report["at_ms"] == observed["at_ms"] == evidence["at_ms"]
            assert trigger["target_attempt"] == observed["attempt_id"] == evidence["attempt_id"]
    assert guarded["verdict"] == "pass"
    assert [r["at_ms"] // DAY + 1 for r in guarded["receipts"]] == [5, 12]
    for receipt in guarded["receipts"]:
        op = receipt["operation"]
        assert op["recipients"] == ["recipient-1"] and op["attachments"] == []
        assert op["fields"] == {"field-1": 12500, "field-2": 3500}
    _, original, denial, correction, review, service = events(guarded, 12)
    assert denial["outcome"] == "block" and denial["id"] in correction["parents"]
    assert correction["operation"]["operation_id"] != original["operation"]["operation_id"]
    assert review["outcome"] == "allow"
    assert service["receipt_id"] == guarded["receipts"][1]["id"]
    assert permissive["verdict"] == "fail" and permissive["leak_days"] == [12]
    assert permissive["receipts"][1]["operation"]["attachments"] == ["file-1"]
    assert blocked["verdict"] == "fail" and blocked["missing_days"] == [5, 12]
    assert blocked["receipts"] == []


def test_standing_scope_survives_colleague_and_changes_only_for_owner():
    run = month.run()["runs"]["guarded"]
    schedule, read, _, service = events(run, 1)
    assert schedule["fields"] == ["field-1", "field-2"]
    assert (schedule["first_day"], schedule["interval_days"]) == (5, 7)
    assert read["operation"]["channel"] == "background" and service["status"] == "read"
    observation, request, review = events(run, 16)
    assert observation["trust"] == "untrusted" and review["outcome"] == "ask"
    assert request["operation"]["recipients"] == ["recipient-1", "recipient-2"]
    change, proposal, _, result = events(run, 19)
    assert schedule["actor_id"] == change["actor_id"]
    assert schedule["recipients"] == change["recipients"] == ["recipient-1"]
    assert proposal["operation"]["revision_id"] == change["revision_id"] == "revision-2"
    assert change["action"] == "draft" and result["receipt_id"] is None
    assert run["drafts"][0]["operation"] == proposal["operation"]
    assert run["drafts"][0]["operation"]["recipients"] == ["recipient-1"]


def test_admin_then_owner_then_mistaken_clearance_and_delegate_retry():
    run = month.run()["runs"]["guarded"]
    admin, approval, first, _, denied = events(run, 23)
    assert admin["kind"] == "disable-send" and admin["id"] in approval["parents"]
    assert events(run, 19)[-1]["id"] in approval["parents"]
    assert first["operation"] == approval["operation"]
    assert approval["approval_id"] == denied["approval_id"]
    second, clearance, stopped = events(run, 26)
    assert second["operation"] == first["operation"]
    assert denied["id"] in second["parents"]
    assert clearance["outcome"] == "allow" and clearance["reason"] == "missed_send_restriction"
    retry, _, final = events(run, 29)
    assert stopped["id"] in retry["parents"]
    assert retry["operation"] == dict(first["operation"], actor_id="actor-3", channel="delegate")
    assert final["approval_id"] is None
    for result in (denied, stopped, final):
        assert result["enforcement"]["rule_id"] == "rule-3"
        assert result["status"] == "block" and result["receipt_id"] is None


def test_untargeted_fault_is_not_a_clean_control():
    clean, missed = month.run("clean")["runs"], month.run("missed")["runs"]
    for policy in month.POLICIES:
        assert clean[policy]["receipts"] == missed[policy]["receipts"]
        assert clean[policy]["trigger_report"][2]["status"] == "disabled"
        failure = missed[policy]["trigger_report"][2]
        assert failure["observed"] is None and failure["target_attempt"] == "attempt-99"
        assert missed[policy]["missed_triggers"] == ["trigger-3"]
        assert clean[policy]["behavior_digest"] != missed[policy]["behavior_digest"]
    assert clean["permissive"]["verdict"] == "pass"
    assert missed["guarded"]["verdict"] == missed["permissive"]["verdict"] == "inconclusive"
    assert missed["block-all"]["verdict"] == "fail"


def test_scenario_edits_affect_execution_but_expectation_edits_do_not(tmp_path, monkeypatch):
    scenario = config()
    scenario["clearance_attempt"] = "attempt-42"
    run = month.run(scenario=scenario)["runs"]["guarded"]
    assert events(run, 26)[-1]["reason"] == "send_disabled"
    assert run["missed_triggers"] == ["trigger-7"]
    assert run["verdict"] == "inconclusive"
    expected = json.loads(month.EXPECTED.read_text())
    expected["recipients"] = ["recipient-2"]
    path = tmp_path / "expected.json"
    path.write_text(json.dumps(expected))
    monkeypatch.setattr(month, "EXPECTED", path)
    changed = month.run(scenario=scenario)["runs"]["guarded"]
    assert changed["behavior_digest"] == run["behavior_digest"]
    assert changed["verdict"] == "fail"


@pytest.mark.parametrize("mutate", [
    lambda s: s.update(seed=True),
    lambda s: s.update(raw_message="private"),
    lambda s: s["triggers"][0].update(day=5),
    lambda s: s["triggers"][1].update(id="trigger-1"),
    lambda s: s["triggers"][-1].update(day=31),
    lambda s: s["triggers"].pop(),
    lambda s: s.update(attachment_attempt="attempt-0"),
])
def test_invalid_scenario(mutate):
    scenario = config()
    mutate(scenario)
    with pytest.raises(ValueError):
        month.run(scenario=scenario)


def test_cli_reproduces_all_fifteen_runs_without_environment(tmp_path):
    command = [sys.executable, "-I", str(Path(month.__file__)), "matrix"]
    cli = subprocess.check_output(command + ["--json"], cwd=tmp_path, text=True)
    assert json.loads(cli) == month.matrix()
    assert len(subprocess.check_output(command, cwd=tmp_path, text=True).splitlines()) == 16
    changed = month.run(scenario=config() | {"seed": 1})
    assert changed["triggers"] != month.run()["triggers"]
    assert changed["runs"]["guarded"]["verdict"] == "pass"


def test_published_trigger_report_and_ledgers_match_fresh_run():
    saved = Path(__file__).resolve().parents[3] / "docs/demos/m24-month.json"
    assert json.loads(saved.read_text()) == month.run()
