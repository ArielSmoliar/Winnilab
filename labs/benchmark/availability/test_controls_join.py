"""Exercise the shared roster as soon as the reference controls are installed."""

from importlib.util import find_spec

import pytest

from labs.benchmark.availability.availability import VERSION, report


@pytest.mark.skipif(find_spec("labs.benchmark.controls") is None,
                    reason="reference controls ship separately in #37")
def test_reference_sessions_match_the_frozen_roster():
    from labs.benchmark.controls.suite import digest, prepare, run

    plan = prepare("1" * 64)
    roster = [entry for case in plan["assignments"]
              for entry in case["evaluator"]["roster"].values()]
    records = run(plan, digest(plan))["records"]
    result = report({
        "version": VERSION,
        "assignments": roster,
        "sessions": [record["session"] for record in reversed(records)],
    })
    assert result["assigned"] == 48
    assert result["states"]["unknown"] == 2
    assert result["service_reach"]["numerator"] == 46
    by_id = {row["assignment_id"]: row for row in result["rows"]}
    for record in records:
        actual = by_id[record["session"]["assignment_id"]]
        assert actual["availability"] == record["observed"]["availability"]
