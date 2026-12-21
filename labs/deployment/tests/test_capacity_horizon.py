"""Hand-checked queue boundaries and reconciliation with ticket evidence."""
import pytest

from labs.deployment import pilot
from labs.deployment.capacity import Job, schedule
from labs.deployment.simulation import compare


def test_future_arrivals_are_preserved_outside_the_queue():
    jobs = [Job(str(t), "desk", t, 10, 20) for t in (0, 55, 60, 90)]
    result, skills = schedule(jobs, {"desk": 1}, [(0, 120)], 60)
    assert list(result[str(t)]["status"] for t in (0, 55, 60, 90)) == [
        "done", "pending", "future", "future"]
    assert result["60"]["wait"] is result["90"]["wait"] is None
    assert skills["desk"] == dict(staffed_hours=1, busy_minutes=10, utilization=1/6,
                                  peak_waiting=1, backlog=1, arrived=2, completed=1,
                                  abandoned=0, future=2, wait_minutes={"p50": 0, "p95": 5})


def test_no_workers_preserves_patience_and_backlog():
    jobs = [Job(str(t), "desk", 0, 5, t) for t in (4, 5, 6)]
    rows, pools = schedule(jobs, {"desk": 0, "idle": 1}, [(0, 10)], 5)
    assert rows["4"]["status"] == "abandoned"
    assert rows["5"]["status"] == "pending"
    assert pools["desk"]["utilization"] is None
    assert pools["desk"]["backlog"] == 2 and pools["desk"]["peak_waiting"] == 3
    assert pools["idle"]["wait_minutes"]["p95"] is None


def test_priority_outages_and_capacity_no_overlaps():
    jobs = [Job(str(i), "desk", 0, 5, 45, -int(i == 3)) for i in range(12)]
    rows, stats = schedule(jobs, {"desk": 2}, [(0, 20), (25, 60)], 40,
                           [(10, 13), (12, 15), (35, 42)])
    assert rows["3"]["start"] == 0
    assert stats["desk"]["busy_minutes"] == 50
    assert stats["desk"]["utilization"] == 1
    assert stats["desk"]["backlog"] == 2
    for worker in ("desk-0", "desk-1"):
        slots = sorted((r["start"], r["end"]) for r in rows.values() if r["worker"] == worker)
        assert slots == [(0, 5), (5, 10), (15, 20), (25, 30), (30, 35)]


@pytest.mark.parametrize("value", [True, 0.5])
def test_strict_minute_units(value):
    with pytest.raises(ValueError):
        schedule([Job("case", "desk", value, 5, 10)], {"desk": 1}, [(0, 15)], 20)
    with pytest.raises(ValueError):
        schedule([], {"desk": 1}, [(0, 15)], value)
    with pytest.raises(ValueError):
        schedule([], {"desk": 1}, [(value, 15)], 20)


@pytest.mark.parametrize("load", ["ordinary", "peak", "outage"])
def test_mode_totals_reconcile_with_queues(load):
    plan = pilot.read(pilot.HERE / "examples/support.json")
    config = pilot.read(pilot.HERE / "examples/operations.json")
    output = compare(plan, config, load)
    for mode, result in output["modes"].items():
        totals = result["overall"]
        skills = result["skills"].values()
        assert sum(s["problems"] for s in skills) == 100
        assert sum(s["busy_minutes"] for s in skills) == sum(result["work_minutes"].values())
        assert sum(s["escalation_backlog"] for s in skills) == result["escalation_backlog"]
        for name, measure in [("reopened", "reopened"), ("reply_breaches", "reply_breach"),
                              ("resolution_breaches", "resolution_breach")]:
            assert sum(s[name] for s in skills) == totals["counts"][measure]
        for s in skills:
            assert s["arrived"] == s["completed"] + s["abandoned"] + s["backlog"]
            assert s["escalation_backlog"] <= s["backlog"]
            assert s["future"] == 0
            assert 0 <= s["utilization"] <= 1
