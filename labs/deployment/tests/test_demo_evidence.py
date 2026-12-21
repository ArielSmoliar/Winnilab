import json

import pytest

from labs.deployment import pilot
from labs.deployment.demo import build
from labs.deployment.evidence import audit
from labs.deployment.simulation import compare

PLAN = pilot.read(pilot.HERE / "examples/support.json")
CONFIG = pilot.read(pilot.HERE / "examples/operations.json")


def test_exact_replay_and_separate_namespaces():
    files = build(PLAN, CONFIG)
    assert files == build(PLAN, CONFIG)
    assert files["report.md"] == (pilot.HERE / "examples/expected-support.md").read_text()
    seen = set()
    for load in ("ordinary", "peak", "outage", "stress"):
        traces = [json.loads(line)["trace"] for line in files[load + ".jsonl"].splitlines()]
        assert len(traces) == (15 if load == "stress" else 300)
        for trace in traces:
            for field in ("assignment_id", "attempt_id"):
                assert trace[field] not in seen
                seen.add(trace[field])
    first, retry = json.loads(files["summary.json"])["controls"]["retry"]
    assert first["assignment_id"] == retry["assignment_id"]
    assert not seen.intersection([first["assignment_id"], first["attempt_id"], retry["attempt_id"]])
    assert first["attempt_id"] != retry["attempt_id"]
    assert not first["diagnostic"] and not first["calls"] and not first["effects"]
    assert retry["diagnostic"] and len(retry["effects"]) == 1


@pytest.mark.parametrize("kind", [
    "lost-refund-reply", "handoff", "approval", "repeat-contact", "reopened",
])
def test_one_missed_trigger_fails_even_if_other_cases_pass(kind):
    result = compare(PLAN, CONFIG)
    matches = [e for row in result["records"] for e in row["trace"]["events"] if e["kind"] == kind]
    assert len(matches) > 1
    matches[-1]["kind"] = "absent"
    with pytest.raises(ValueError, match="refund|handoff|approval|contact|reopening"):
        audit(PLAN, CONFIG, "ordinary", result)


@pytest.mark.parametrize("error", [
    "missing", "duplicate", "attempt", "world", "score", "total", "follow", "origin",
])
def test_reject_contradictions(error):
    result = compare(PLAN, CONFIG)
    rows = result["records"]
    if error == "missing":
        rows.pop()
    elif error == "duplicate":
        rows[-1] = rows[0]
    elif error == "attempt":
        rows[0]["trace"]["attempt_id"] += ".attempt-2"
    elif error == "world":
        rows[0]["trace"]["world"]["order"] = "different"
    elif error == "score":
        rows[0]["score"]["durable"] = not rows[0]["score"]["durable"]
    elif error == "total":
        result["modes"]["ai-first"]["overall"]["assigned"] += 1
    elif error == "follow":
        result["horizon"] -= 10 * 1440
    else:
        result["observation"] = "measured"
    with pytest.raises(ValueError):
        audit(PLAN, CONFIG, "ordinary", result)


@pytest.mark.parametrize("error", [
    "end", "worker", "follow_job", "minutes", "busy", "shift", "capacity", "work_minutes",
    "backlog", "policy", "conflict",
])
def test_audit_reconciles_recorded_work_and_policy(error):
    result = compare(PLAN, CONFIG)
    traces = [row["trace"] for row in result["records"]]
    summary = result["modes"]["ai-first"]
    skills = summary["skills"]
    if error == "end":
        traces[0]["job"]["end"] = -2
    elif error == "worker":
        traces[0]["job"]["worker"] = "specialist-0"
    elif error == "follow_job":
        next(t["follow_job"] for t in traces if t["follow_job"])["start"] = -1
    elif error == "minutes":
        minutes = next(t["minutes"] for t in traces if t["minutes"]["service"])
        minutes["service"] -= 1
        minutes["supervision"] += 1
    elif error == "busy":
        skills["general"]["busy_minutes"] = -42
    elif error == "shift":
        skills["general"]["busy_minutes"] += 1
        skills["specialist"]["busy_minutes"] -= 1
    elif error == "capacity":
        skills["specialist"]["staffed_hours"] += 1
    elif error == "work_minutes":
        summary["work_minutes"]["rework"] += 1
    elif error == "backlog":
        summary["escalation_backlog"] += 1
    else:
        condition = "normal" if error == "policy" else "policy-conflict"
        trace = next(t for t in traces if t["mode"] == "ai-assisted"
                     and t["world"]["condition"] == condition)
        lookup = next(e for e in trace["events"] if e["kind"] == "policy-lookup")
        lookup["versions"] = ["policy-1"] if error == "policy" else ["policy-2"]
    with pytest.raises(ValueError, match="scheduled|totals|policy lookup"):
        audit(PLAN, CONFIG, "ordinary", result)


@pytest.mark.parametrize("horizon", [9000, 9121, 9122, 9123])
def test_repeat_contact_window_is_half_open(horizon):
    plan = dict(PLAN, deployment=dict(PLAN["deployment"], follow_up_days=1))
    result = compare(plan, CONFIG, horizon=horizon)
    assert result["comparable"]
    result["records"].reverse()
    audit(plan, CONFIG, "ordinary", result)
    traces = [r["trace"] for r in result["records"] if r["score"]["case_id"] == "support-072"]
    assert len(traces) == 3
    for trace in traces:
        world = trace["world"]
        assert world["arrival"] + world["follow_delay"] == 9122
        contacts = [e["at"] for e in trace["events"] if e["kind"] == "repeat-contact"]
        assert contacts == ([9122] if horizon > 9122 else [])
        assert (trace["follow_job"] is not None) == (horizon > 9122)


def test_incomplete_follow_up_still_prevents_comparison():
    result = compare(PLAN, CONFIG, horizon=9000)
    assert not result["comparable"]
    with pytest.raises(ValueError, match="incomplete follow-up"):
        audit(PLAN, CONFIG, "ordinary", result)
