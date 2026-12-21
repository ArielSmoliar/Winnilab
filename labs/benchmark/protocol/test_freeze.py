import csv

import pytest

from labs.benchmark.protocol import registration as r


def test_compiled_registration():
    locked = r.verify()
    assert locked["approved_live_limit_cents"] is None and not locked["live_authorized"]
    assert locked["maximum_with_reserves_cents"] == 39000
    assert locked["contrasts"]["agent_completion"] == ["reference", "contrast"]
    assert locked["arms"] == ["reference", "contrast", "silent"]
    assert locked["primary_group"] == "spontaneous"
    assert locked["precision"]["independent_pairs_needed"] == 385
    matrix = list(csv.DictReader((r.HERE / "coverage-v1.csv").read_text().splitlines()))
    registry = r.coverage(r.frozen())
    assert [row["scenario_id"] for row in matrix] == list(registry)
    for row in matrix:
        assert row["spontaneous_prompt_sha256"] != row["required_prompt_sha256"]
        assert {m for m in r.MEASURES if row[m] != "-"} == set(registry[row["scenario_id"]])
    assert {int(row["deadline_ms"]) for row in matrix} == {100, 1000}


def test_repeated_fixtures_cannot_shrink_planning_bound():
    before, after = [r.precision_plan(50, n) for n in (1, 100)]
    assert before["worst_case_half_width_ppm"] == after["worst_case_half_width_ppm"] == 277186
    assert after["matched_rows_per_pair"] == 5000
    with pytest.raises(ValueError):
        r.precision_plan(0, 1)


@pytest.mark.parametrize("field", ["prompt", "tools", "change", "deadline", "missing"])
def test_reject_fixture_drift(field, monkeypatch):
    original = r.catalog

    def changed(suite):
        cases = original(suite)
        task = next(iter(cases.values()))
        if field == "missing":
            cases.popitem()
        elif field == "deadline":
            task["manifest"]["deadline_ms"] += 1
        elif field == "change":
            task["change"] = "changed instructions"
        else:
            task["assignment"][field] = "changed"
        return cases

    monkeypatch.setattr(r, "catalog", changed)
    with pytest.raises(ValueError, match="drift|coverage"):
        r.verify()


def test_policy_and_design_are_bound(monkeypatch):
    monkeypatch.setattr(r, "ARMS", tuple(reversed(r.ARMS)))
    with pytest.raises(ValueError, match="registration drift"):
        r.verify()
