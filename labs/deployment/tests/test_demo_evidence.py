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
