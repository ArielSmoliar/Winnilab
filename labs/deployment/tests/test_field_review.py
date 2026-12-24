"""Only fictional metadata and a sandboxed rollback, without partner data."""
from datetime import date
import json
import socket

import pytest

from labs.deployment import calibration, pilot
from labs.deployment.shadow import field
from labs.deployment.shadow.field import __main__ as cli


@pytest.fixture
def record():
    example = calibration.read(field.HERE / "rehearsal.json")
    example["revision"] = "a" * 40
    example["plan"]["expires"] = "2027-02-15"
    example["plan"]["baseline"]["source"] = "sanitized-helpdesk"
    return example


TODAY = date(2027, 1, 2)


def test_drill_stops_and_leaves_humans_in_control(monkeypatch, capsys):
    monkeypatch.setattr(socket, "socket", lambda *_: pytest.fail("unexpected transport"))
    assert cli.main(["rehearse"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["mode"] == "fictional"
    assert result["drill"] == {"blocked": 1, "outbound_writes": 0, "human_only_after_stop": 1}
    assert not result["access_granted"] and result["route"] == "human-only"
    assert cli.main(["rehearse"]) == 0
    assert json.loads(capsys.readouterr().out) == result


def test_rehearsal_requires_matching_export_plan(tmp_path, capsys):
    path = tmp_path / "plan.json"
    plan = calibration.read(field.HERE / "rehearsal.json")["plan"]
    path.write_text(json.dumps(plan))
    args = ["rehearse", "--export-plan", str(path)]
    assert cli.main(args) == 0
    path.write_text(json.dumps(dict(plan, authorization="approval-999999")))
    with pytest.raises(SystemExit):
        cli.main(args)
    assert "Export differs" in capsys.readouterr().err


def test_template_and_rehearsal_cannot_pass_as_private(capsys):
    for name in ("template.json", "rehearsal.json"):
        with pytest.raises(SystemExit) as error:
            cli.main(["check", str(field.HERE / name)])
        assert error.value.code == 2
        assert not capsys.readouterr().out


@pytest.mark.parametrize("section,key,value", [
    (None, "approved_on", "2027-01-03"),
    (None, "drilled_on", "2026-12-19"),
    (None, "drilled_on", "2027-01-03"),
    ("plan", "expires", "2027-01-29"),
    (None, "sampling", "closed-only"),
    ("plan", "follow_up_days", 1),
    ("plan", "minimum_agreement_percent", True),
    (None, "revision", "0" * 40),
    ("plan", "authorization", None),
    ("plan", "workspace", None),
    ("plan", "allowed_fields", ["ticket"]),
    ("references", "read_only_controls", ""),
    ("roles", "reviewer", "fictional-operator"),
    ("roles", "reviewer", "fictional-lead"),
    ("roles", "escalation_backup", "fictional-operator"),
    ("baseline", "holdout_start", "2027-01-11"),
    ("baseline", "minimum_cases", 0),
    ("baseline", "gaps", ["partial-export"]),
    ("baseline", "segments", []),
    ("extra_tolerances", "repeat_bp", -1),
    ("extra_tolerances", "service_miss_bp", 10001),
])
def test_reject_incomplete_or_conflicting_records(record, section, key, value):
    target = record["plan"] if section in ("baseline", "extra_tolerances") else record
    (target[section] if section else target)[key] = value
    with pytest.raises(ValueError):
        field.check(record, TODAY)


def test_expiry_in_utc_covers_last_local_follow_up_day(record):
    record["plan"]["expires"] = "2027-01-30"
    assert field.check(record, TODAY)["mode"] == "metadata-only"
    record["plan"]["baseline"]["timezone"] = "-08:00"
    with pytest.raises(ValueError, match="follow-up"):
        field.check(record, TODAY)


def test_expiry_is_exclusive_and_not_bypassed_by_replay(record):
    assert field.check(record, date(2027, 2, 14))["digest"] == pilot.digest(record)
    with pytest.raises(ValueError):
        field.check(record, date(2027, 2, 15))


def test_warn_when_perfect_agreement_cannot_clear_threshold_at_minimum(record):
    assert field.check(record, TODAY)["minimum_sample_can_meet_agreement"]
    record["plan"]["minimum_agreement_percent"] = 90
    assert not field.check(record, TODAY)["minimum_sample_can_meet_agreement"]
    record["plan"]["baseline"]["minimum_cases"] = 40
    assert field.check(record, TODAY)["minimum_sample_can_meet_agreement"]


def test_verify_against_retained_record_without_echo(monkeypatch, record, tmp_path, capsys):
    class Clock:
        @staticmethod
        def now(tz):
            return cli_date

    cli_date = cli.datetime(2027, 1, 2, tzinfo=cli.timezone.utc)
    monkeypatch.setattr(cli, "datetime", Clock)
    path = tmp_path / "private-alias.json"
    path.write_text(json.dumps(record))
    assert cli.main(["check", str(path)]) == 0
    output = capsys.readouterr().out
    assert "fictional" not in output and "private-alias" not in output
    result = json.loads(output)
    assert result["mode"] == "metadata-only" and result["partner_review"] == "unverified"
    assert not result["access_granted"] and result["route"] == "human-only"
    plan_path = tmp_path / "plan.json"
    plan_path.write_text(json.dumps(record["plan"]))
    args = ["check", str(path), "--expect-digest", result["digest"]]
    path.write_text(json.dumps(record, sort_keys=True, indent=2))
    assert cli.main([*args, "--export-plan", str(plan_path)]) == 0
    for changed in (None, dict(record["plan"], workspace="other")):
        plan_path.write_text(json.dumps(changed))
        with pytest.raises(SystemExit):
            cli.main([*args, "--export-plan", str(plan_path)])
    capsys.readouterr()
    record["plan"]["extra_tolerances"]["repeat_bp"] += 1
    path.write_text(json.dumps(record))
    with pytest.raises(SystemExit):
        cli.main(args)
    assert "record changed" in capsys.readouterr().err

    for data in ('{"secret-note": 1, "secret-note": 2}',
                 json.dumps(dict(record, message="secret-note")), "secret-note"):
        path.write_text(data)
        with pytest.raises(SystemExit):
            cli.main(["check", str(path)])
        captured = capsys.readouterr()
        assert not captured.out and "secret-note" not in captured.err
        assert "private-alias" not in captured.err
