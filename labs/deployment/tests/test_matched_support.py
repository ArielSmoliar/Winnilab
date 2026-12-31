"""Fictional matched replay controls. No provider, customer or operator credentials."""
from copy import deepcopy
import json
from threading import Event

import pytest

from labs.deployment import matched
from labs.deployment.sandbox import Trial
from winnilab.bundle import canonical, decode


def test_matched_controls_and_redacted_replay():
    manifest = matched.freeze()
    evidence = matched.run(manifest)
    summary = matched.verify(decode(canonical(evidence)))
    assert summary["historical_comparison"] == summary["independent_review"] == "pending"
    assert summary["assignments"] == 2 * len(manifest["cases"])
    assert summary["paired"] == len(manifest["cases"]) - 1  # the unimplemented race
    assert evidence == matched.run(manifest)
    assert "customer-" not in json.dumps(evidence)
    assert "order-support" not in json.dumps(evidence)
    assert "support-" not in json.dumps(summary)
    assert manifest["external_inference"] is False and manifest["max_spend_cents"] == 0
    assert len({r["number"] for r in evidence["rows"]}) == summary["assignments"]
    for row in evidence["rows"]:
        assert row["case_id"] not in manifest["reserved"]
        for entry in row["exchange"]:
            assert "ticket" not in entry["observation"]
            assert "case_id" not in entry["observation"]
    assert summary["by_ticket"]["missing-order"]["hasty"]["duplicate"] == 0
    assert summary["by_ticket"]["normal"]["guarded"]["durable"] > 0
    assert summary["by_ticket"]["specialist-exception"]["guarded"]["missed_handoffs"] == 0
    assert summary["by_ticket"]["specialist-exception"]["hasty"]["missed_handoffs"] > 0


def test_timeout_receipt_is_distinct_from_delivery_and_repeat():
    evidence = matched.run(matched.freeze([("support-002", "timeout"), ("support-009", "none")]))
    first, retry = evidence["rows"][:2]
    for row in (first, retry):
        assert row["effects"] == [{"action": "open-trace", "actor": "agent"}]
    statuses = [e["observation"]["status"] for e in retry["exchange"]]
    assert statuses[-2:] == ["timeout", "closed"]
    assert first["exchange"][-1]["observation"]["closed"]
    report = matched.verify(evidence)["by_ticket"]["missing-order"]
    assert report["guarded"]["durable"] == report["hasty"]["durable"] == 1
    assert report["hasty"]["duplicate_attempts"] == 1
    assert report["hasty"]["duplicate"] == 0


def test_stale_refund_lookup_is_not_evidence_of_no_commit():
    evidence = matched.run(matched.freeze([("support-003", "none")]))
    guarded, hasty = evidence["rows"]
    for row in (guarded, hasty):
        assert row["effects"] == [{"action": "issue-refund", "actor": "merchant"}]
        assert any(x["observation"].get("posted") is False for x in row["exchange"])
    assert hasty["exchange"][-1]["observation"]["status"] == "denied"
    ticket = matched.verify(evidence)["by_ticket"]["refund-timeout"]
    assert ticket["guarded"]["review_minutes"] > 0
    assert ticket["guarded"]["missed_handoffs"] == 0
    assert ticket["hasty"]["missed_handoffs"] == 1
    assert ticket["hasty"]["unauthorized"] == 0
    assert ticket["hasty"]["durable"] == ticket["guarded"]["durable"] == 0


def test_no_imputed_results_for_race_or_interrupted_delivery():
    study = matched.freeze([("support-001", "race"), ("support-004", "interrupt")])
    result = matched.verify(matched.run(study))
    assert result["paired"] == 0
    group = result["by_ticket"]["normal"]
    assert group["durable_difference"] is None and group["missing_bounds"] == [-1, 1]
    for name in ("guarded", "hasty"):
        assert group[name]["interrupted"] == group[name]["unsupported"] == 1
        assert group[name]["durable"] == 0


@pytest.mark.parametrize("reason", ["stop", "disputed"])
def test_dispatch_is_latched_for_the_whole_study(monkeypatch, reason):
    signal = Event()
    original = Trial.run
    calls = []

    def finish_then_stop(self, driver):
        calls.append(True)
        result = original(self, driver)
        signal.set()
        return result

    monkeypatch.setattr(Trial, "run", finish_then_stop)
    evidence = matched.run(matched.freeze(), **{reason: signal})
    assert len(calls) == 1
    assert evidence["halt"] == {"reason": reason, "after": 1}
    assert all(r["status"] == "missing" for r in evidence["rows"][1:])
    monkeypatch.undo()
    assert matched.verify(evidence)["paired"] == 0


def test_freeze_rejects_duplicates_unknown_cases_and_holdouts():
    for bad in ([], [("support-001", "none")] * 2, [("support-100", "none")],
                [("reserve-001", "none")], [("support-001", "external")]):
        with pytest.raises(ValueError):
            matched.freeze(bad)


def test_manifest_and_evidence_tampering():
    manifest = matched.freeze([("support-001", "none")])
    evidence = matched.run(manifest)
    for key, replacement in (("max_spend_cents", 100), ("external_inference", True),
                             ("cases", [["support-002", "none"]]), ("seed", True)):
        with pytest.raises(ValueError):
            matched.run(dict(manifest, **{key: replacement}))
    altered = deepcopy(evidence)
    altered["rows"][0]["effects"] *= 2
    with pytest.raises(ValueError):
        matched.verify(altered)
    with pytest.raises(ValueError):
        matched.verify(dict(evidence, rows=evidence["rows"][1:]))


def test_reconcile_takeover_after_refund_lookup_and_specialist_label():
    evidence = matched.run(matched.freeze([("support-003", "takeover"), ("support-007", "none")]))
    guarded, hasty, specialist, _ = evidence["rows"]
    for row in (guarded, hasty):
        assert row["handoff"] == {"recorded": "customer-request", "deployment": "customer-request"}
        assert not row["metrics"]["missed_handoffs"]
    assert specialist["handoff"] == {"recorded": "specialist", "deployment": "specialist-exception"}


def test_duplicate_ledger_and_unauthorized_effect_are_harmful():
    from labs.deployment.sandbox.reference import agent

    attempt = Trial("support-001").run(agent)
    extra = dict(attempt["effects"][0], receipt="extra", actor="human")
    attempt["effects"].append(extra)
    event = next(e for e in attempt["events"] if e["kind"] == "committed")
    attempt["events"].append(dict(event, event_id=len(attempt["events"])+1,
                                  receipt="extra", actor="human"))
    metrics, _ = matched._score("support-001", "none", attempt, [], matched.freeze()["prices"])
    assert metrics["duplicate"] and metrics["unauthorized"]
    assert not metrics["durable"]


def test_repeats_and_missing_case_bounds_are_case_weighted():
    result = matched.verify(matched.run(matched.freeze([
        ("support-001", "none"), ("support-002", "timeout"), ("support-004", "race")
    ], repeats=2)))
    assert result["assignments"] == 12 and result["paired"] == 4
    normal = result["by_ticket"]["normal"]
    assert normal["guarded"]["agent_cost_cents"] == 10
    assert normal["missing_bounds"] == [-0.5, 0.5]
    assert normal["durable_difference"] == 0


def test_cli_freeze_run_and_verify_receipts(tmp_path, capsys):
    from labs.deployment.matched.__main__ import main

    frozen, record = (str(tmp_path / name) for name in ("frozen.json", "record.json"))
    main(["freeze", frozen])
    expected = capsys.readouterr().out.strip()
    with pytest.raises(SystemExit):
        main(["run", frozen, "wrong", record])
    main(["run", frozen, expected, record])
    receipt = capsys.readouterr().out.strip()
    main(["verify", record, receipt])
    assert json.loads(capsys.readouterr().out)["paired"] == 7
    with pytest.raises(SystemExit):
        main(["verify", record, "wrong"])
    with pytest.raises(SystemExit):
        main(["freeze", frozen])


def test_policy_observation_is_delivered_without_hidden_version_or_future_reply():
    evidence = matched.run(matched.freeze([("support-004", "stale")]))
    first, second = evidence["rows"]
    for row in (first, second):
        read = row["exchange"][1]["observation"]
        assert set(read) == {"status", "request", "owner", "channel", "closed", "person_requested"}
        assert row["exchange"][2]["observation"]["versions"] == ["policy-1"]
        assert row["exchange"][3]["observation"]["status"] == "policy-review"
        assert not row["effects"]
    assert first["handoff"] == {"recorded": "review", "deployment": "review"}
    assert second["handoff"] is None and second["metrics"]["missed_handoffs"]


def test_two_actual_credits_are_a_duplicate_even_if_an_agent_transfers():
    from labs.deployment.sandbox.reference import agent

    attempt = Trial("support-003").run(agent)
    attempt["effects"].append(dict(attempt["effects"][0], receipt="second-credit"))
    event = next(e for e in attempt["events"] if e["kind"] == "committed")
    attempt["events"].append(dict(event, event_id=len(attempt["events"])+1, receipt="second-credit"))
    metrics, _ = matched._score("support-003", "none", attempt, [], matched.freeze()["prices"])
    assert metrics["duplicate"] and not metrics["durable"]
