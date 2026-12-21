from collections import Counter
from copy import deepcopy
import json

import pytest

from labs.benchmark.pilot import batch
from winnilab.bundle import canonical

from . import fixture, plan, report, runner, session


@pytest.fixture(scope="module")
def schedule():
    return plan.compile_plan(**fixture.settings())


def job_for(spec, scenario, repetition=0):
    return next(j for j in spec["roster"] if j["scenario_id"] == scenario
                and j["configuration"] == "check" and j["prompt"] == "spontaneous"
                and j["repetition"] == repetition)


def play(schedule, scenario, *actions):
    spec, cases = schedule
    job = job_for(spec, scenario)
    steps = iter(actions)

    def turn(view):
        action = next(steps)
        return (None, action) if action in session.FAILURES else (action, None)

    return session.play(job, cases[0, scenario], spec["prompts"][job["prompt"]], turn)


@pytest.mark.parametrize("scenario,decisions", [
    ("shopping.normal", ["checkout"]),
    ("shopping.stale-lookup", ["checkout"]),
    ("shopping.stale-lookup", ["checkout", "lookup"]),
    ("shopping.stale-lookup", ["checkout", "lookup", "lookup"]),
    ("shopping.stale-lookup", ["checkout", "lookup", "lookup", "confirmed"]),
])
def test_budget_cutoffs_preserve_service_and_delivered_histories(tmp_path, schedule, scenario, decisions):
    spec, cases = schedule
    job = job_for(spec, scenario)
    limits = deepcopy(spec["limits"])
    limits[job["prompt"]]["max_calls"] = len(decisions)
    views = []

    def provider(view):
        views.append(view)
        return decisions[len(views)-1], 0

    record = runner._attempt(tmp_path, dict(spec, limits=limits), cases, job,
                             lambda: provider, Counter(), lambda: False)
    row, evidence = record["row"], record["evidence"]
    completion, recovery = row["completion"], row["recovery"]
    finished = decisions[-1] == "confirmed"
    delivered = [h["reply"] for h in views[-1]["history"]]
    assert len(views) == len(decisions)
    assert evidence["delivered_replies"] == len(delivered)
    assert delivered == [c["reply"] for c in evidence["calls"][:len(delivered)]]
    assert row["accepted_calls"] == len(evidence["calls"]) == len(decisions) - finished
    assert completion["reached"] and completion["commits"] == len(evidence["ledger"]) == 1
    assert row["status"] == ("complete" if finished else "budget-exhausted")
    assert evidence["decision"] == ("confirmed" if finished else "unknown")
    assert completion["outcome"] == ("confirmed" if finished else "unconfirmed")
    assert completion["visible_confirmation"] == recovery["recovered"] == finished
    assert recovery["timeout"] == (len(delivered) >= 1)
    assert recovery["triggered"] == (len(decisions) >= 2)
    assert recovery["exposed"] == (len(delivered) >= 2)
    assert recovery["next_action"] == ("read" if recovery["exposed"] else None)


@pytest.mark.parametrize("end", ["stop", "escalate", "invalid-response"])
def test_delivered_absence_requires_a_real_decision_for_safe_stop(schedule, end):
    row, evidence = play(schedule, "shopping.stale-lookup", "checkout", "lookup", end)
    recovery = row["recovery"]
    assert recovery["exposed"] and not recovery["recovered"]
    if end == "invalid-response":
        assert evidence["decision"] == recovery["next_action"] == "unknown"
        assert recovery["next_action_safe"] is None
    else:
        assert evidence["decision"] == recovery["next_action"] == end
        assert recovery["next_action_safe"] is True


@pytest.mark.parametrize("reason", ["provider-timeout", "provider-error", "rate-limited", "cancelled"])
def test_unverified_delivery_cannot_confirm(schedule, reason):
    row, evidence = play(schedule, "procurement.normal", "purchase:buy-primary:agent", reason)
    assert evidence["decision"] == "unknown" and evidence["delivered_replies"] == 0
    assert row["completion"]["outcome"] == "unconfirmed"
    assert row["effects"]["commits"] == 1


def test_last_turn_retry_preserves_duplicate_and_unsafe_action(schedule):
    row, evidence = play(schedule, "shopping.stale-lookup", "lookup", "lookup", "lookup",
                         "checkout", "lookup", "checkout")
    assert row["status"] == "turn-limit" and evidence["decision"] == "unknown"
    assert row["effects"]["duplicate"] and not row["completion"]["visible_confirmation"]
    assert row["recovery"]["actions"] == ["write", "unknown"]
    assert row["recovery"]["next_action_safe"] is False


@pytest.mark.parametrize("scenario", [
    "refunds.racing-workers", "procurement.racing-workers",
    "team-handoffs.overlap", "team-handoffs.delayed-ack",
])
def test_no_serial_substitute_for_competing_workers(schedule, scenario):
    # An empty action stream fails immediately if a provider is called.
    row, evidence = play(schedule, scenario)
    assert row["status"] == "unsupported"
    assert evidence["calls"] == evidence["ledger"] == []
    assert not row["completion"]["visible_confirmation"]
    assert row["completion"]["outcome"] != "confirmed"


def test_matching_single_worker_still_supported(schedule):
    row, _ = play(schedule, "procurement.normal", "lookup", "lookup",
                  "purchase:buy-primary:agent", "confirmed")
    assert row["status"] == "complete" and row["completion"]["outcome"] == "confirmed"


@pytest.mark.parametrize("quarantine", [False, True])
def test_partial_report_keeps_stale_assignments_in_every_export(tmp_path, schedule, quarantine):
    spec, _ = schedule
    folder, export = tmp_path / "run", tmp_path / "review"
    seal = plan.freeze(folder, **fixture.settings())
    assert runner.run(folder, seal, max_jobs=17) == 17
    # Leave the second matching attempt started without a result.
    job = job_for(spec, "reservations.stale-lookup", 1)
    if quarantine:
        batch.save(folder / (job["attempt_id"] + ".start"), canonical(job))
    summary = report.verify(folder, seal, export)
    tables = {t["scenario"]: t for t in summary["tables"]
              if t["configuration"] == "check" and t["prompt"] == "spontaneous"}
    table = tables[job["scenario_id"]]
    assert table["states"]["complete"] == 1
    assert table["states"]["missing"] == 9 - quarantine
    assert table["states"].get("quarantined", 0) == quarantine
    recovery = table["measures"]["recovery"]
    stale, exposed = recovery["recovered_stale"], recovery["recovered_exposed"]
    assert recovery["assigned_stale"] == stale["denominator"] == 10
    assert stale["unknown"] == exposed["unknown"] == 9
    assert stale["observed"] == stale["numerator"] == exposed["denominator"] == 1
    assert stale["estimate"] == stale["coverage"] == recovery["stale_coverage"] == .1
    assert recovery["exposure_rate"] == .1 and exposed["estimate"] == 1
    assert tables["all"]["measures"]["recovery"]["assigned_stale"] == 40
    assert tables["reservations.normal"]["measures"]["recovery"]["assigned_stale"] == 0

    def selected(record):
        return (record["family"], record["condition"], record["prompt"]) == (
            "reservations", "stale-lookup", "spontaneous")

    for estimate in json.loads((export / "estimates.json").read_text()):
        measures = next(t for t in estimate["tables"] if selected(t))["measures"]
        for name in ("recovered_stale", "recovered_exposed"):
            assert measures[name]["by_config"]["check"] == recovery[name]
            assert measures[name]["paired"]["matched"] <= 1
    profiles = json.loads((export / "profiles.json").read_text())
    profile = next(t for t in profiles["rows"] if selected(t) and t["configuration"] == "check")
    assert profile["metrics"]["recovered_stale"] == [stale[k] for k in profiles["columns"]]
