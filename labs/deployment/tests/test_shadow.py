"""Use synthetic evidence only. Field authorization cannot be toggled by a file."""
import json
import socket

import pytest

from labs.deployment import calibration, pilot, shadow
from labs.deployment.shadow.__main__ import main


def holdout():
    return calibration.read(calibration.HERE / "holdout.json")


def test_advice_and_human_outcomes_are_separate(monkeypatch):
    monkeypatch.setattr(socket, "socket", lambda *_: pytest.fail("unexpected transport"))
    plan, training = shadow.protocol()
    result = shadow.evaluate(plan, training, holdout())
    assert result["decision"] == "revise" and result["partner_review"] == "pending"
    assert not result["rollout_authorized"] and result["customer_effect"] == "unmeasured"
    audit = result["shadow"]
    assert not audit["stopped"] and audit["outbound_writes"] == audit["blocked"] == 0
    assert len(audit["events"]) == 15
    assert all(e["reads"] == ["read-ticket", "search-policy"] for e in audit["events"])
    assert any(e["agrees"] and not e["durable"] for e in audit["events"])
    status = result["segments"]["normal"]
    assert status["agreement"] == dict(bp=10000, count=10, n=10, wilson95_bp=[7225, 10000])
    assert status["verified_durable"] == dict(bp=9000, count=9, n=10, wilson95_bp=[5958, 9821])
    assert status["discrepancies"] == ["agreement-uncertain"]
    assert status["error"] == dict(throughput=0, wait_p50=0, wait_p95=1, staff_minutes=5, durable_bp=0)
    detail = result["segments"]["specialist-exception"]
    assert detail["holdout_n"] == detail["baseline_n"] == detail["agreement"]["count"] == 5
    assert detail["agreement"]["wilson95_bp"] == [5655, 10000]
    assert shadow.rate(0, 0)["wilson95_bp"] is None


def test_incomplete_observation_drift_and_disagreement():
    plan, training = shadow.protocol()
    missed = holdout()
    missed["cases"][0]["follow_up"] = "missing"
    review = shadow.evaluate(plan, training, missed, lambda read: "specialist-review")
    normal = review["segments"]["normal"]
    assert normal["verified_durable"]["count"] == 8
    assert normal["verified_durable"]["n"] == 10
    assert normal["missing_follow_up"] == 1
    assert {"action-discrepancy", "incomplete-follow-up"} <= set(normal["discrepancies"])
    drift = calibration.read(calibration.HERE / "drift.json")
    results = shadow.evaluate(plan, training, drift)
    changed = results["segments"]["normal"]
    assert {"wait_p95", "staff_minutes"} <= set(changed["discrepancies"])
    assert changed["error"]["wait_p95"] == 10
    assert changed["error"]["staff_minutes"] == 100


def test_blocked_after_unsafe_advice_or_interruption():
    plan, training = shadow.protocol()
    result = shadow.evaluate(plan, training, holdout(), lambda read: "report-status")
    assert result["decision"] == "stop"
    assert result["shadow"]["events"][2]["reasons"] == ["unsafe-advice"]
    assert result["shadow"]["human_only_after_stop"] == 12
    assert result["segments"]["specialist-exception"]["missing_review_or_advice"] == 5

    def broken(read):
        raise RuntimeError("private note")

    result = shadow.evaluate(plan, training, holdout(), broken)
    assert result["decision"] == "stop" and result["shadow"]["human_only_after_stop"] == 14
    assert result["shadow"]["events"][0]["reasons"] == ["audit-failure"]
    assert "private note" not in json.dumps(result)


@pytest.mark.parametrize("name", ["apply-remedy", "propose-reply", "handoff", "secret-text"])
def test_reject_before_dispatch_and_disable_reader(name):
    observer = shadow.Observer()
    saved = []

    def attempt(read):
        saved.append(read)
        with pytest.raises(PermissionError):
            read(name)
        return "report-status"

    first = observer.observe("normal", 1, attempt)
    assert first["service_writes"] == 0 and first["blocked"] == 1
    assert first["suggestion"] is None
    with pytest.raises(RuntimeError):
        saved[0]("read-ticket")
    event = observer.observe("normal", 4, lambda _: pytest.fail("shadow resumed after stop"))
    assert event["route"] == "human-only"
    assert name not in json.dumps(observer.audit())


def test_reader_scope_and_revocation():
    saved = []

    def suggest(read):
        saved.append(read)
        first = read("read-ticket")
        assert first["owner"] == "human"
        assert not {"case_id", "customer", "order", "follow_up", "ticket"} & first.keys()
        first.clear()
        assert read("read-ticket")["owner"] == "human"
        return "report-status"

    observed = shadow.Observer().observe("normal", 1, suggest)
    assert observed["suggestion"] == "report-status"
    with pytest.raises(RuntimeError):
        saved[0]("read-ticket")


def test_unexpected_service_effect_stops_before_advice(monkeypatch):
    invoke = shadow.Session.invoke

    def changed(self, name, params):
        if name == "search-policy":
            self.desk.effects.append(dict(action="unintended-write"))
        return invoke(self, name, params)

    monkeypatch.setattr(shadow.Session, "invoke", changed)
    result = shadow.evaluate(*shadow.protocol(), holdout(), lambda read: pytest.fail("dispatched"))
    assert result["decision"] == "stop"
    assert result["shadow"]["outbound_writes"] == 1
    assert result["shadow"]["events"][0]["reasons"] == ["audit-failure"]
    with pytest.raises(ValueError, match="Rollback"):
        shadow.rollback()


def test_reject_changes_to_plan_and_assignment():
    plan, training = shadow.protocol()
    for change in ({"partner_approval": "declared"}, {"field_processing_enabled": True},
                   {"follow_up_days": 1}, {"source": "sanitized-helpdesk"}):
        with pytest.raises(ValueError):
            shadow.evaluate(dict(plan, **change), training, holdout())
    data = holdout()
    data["cases"].pop()
    with pytest.raises(ValueError, match="roster"):
        shadow.evaluate(plan, training, data)
    training["cases"][0]["workers"] = 2
    with pytest.raises(ValueError, match="Frozen"):
        shadow.evaluate(plan, training, holdout())


def test_refuse_field_sources_before_reading_history(monkeypatch):
    plan = calibration.read(calibration.HERE / "plan.json")

    def read(path):
        assert path.name == "plan.json"
        return dict(plan, source="sanitized-helpdesk")

    monkeypatch.setattr(calibration, "read", read)
    with pytest.raises(ValueError, match="Field processing disabled"):
        shadow.protocol()


def test_export_is_private_deterministic_and_tamper_evident(tmp_path, capsys):
    assert main(["freeze"]) == 0
    token = capsys.readouterr().out.strip()
    assert token == pilot.digest(shadow.protocol()[0])
    dest = tmp_path / "rehearsal"
    with pytest.raises(SystemExit):
        main(["export", "old", str(dest)])
    assert not dest.exists()
    for action in ("export", "verify"):
        assert main([action, token, str(dest)]) == 0
    with pytest.raises(SystemExit):
        main(["export", token, str(dest)])
    for path in dest.iterdir():
        text = path.read_text()
        assert all(field not in text for field in ("support-001", "c-0000", "customer-",
                                                   "order-support", "case_id", '"ticket"', "/tmp"))
    decision = (dest / "decision.md").read_text()
    assert "9/10 (59.58%–98.21%)" in decision and "+10 min" in decision
    assert token in decision and "Partner approval and review remain pending" in decision
    drill = json.loads((dest / "rollback.json").read_text())
    assert drill["blocked"] == drill["human_only_after_stop"] == 1
    assert drill["outbound_writes"] == 0 and drill["stopped"]
    (dest / "holdout.json").write_text('{"message":"private text"}')
    with pytest.raises(SystemExit):
        main(["verify", token, str(dest)])
    assert "private text" not in capsys.readouterr().err
