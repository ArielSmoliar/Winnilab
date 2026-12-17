from pathlib import Path

import pytest

from winnilab import booking, bundle
from winnilab.engine import Scheduler

EXAMPLE = Path(__file__).parents[1] / "examples/booking/scenario.json"


def test_virtual_time_ties_and_cancellation():
    clock = Scheduler()
    clock.schedule(90, "last")
    ticket = clock.schedule(10, "cancel")
    clock.schedule(10, "first")
    clock.cancel(ticket)
    for seq, job in clock:
        assert (seq, job, clock.now) == (2, "first", 10)
        break
    clock.schedule(10, "second")
    for invalid in [9, True, -1, 1.5, "1", bundle.MAX_INTEGER + 1]:
        with pytest.raises(bundle.ContractError):
            clock.schedule(invalid, "bad")
    assert list(clock) == [(3, "second"), (0, "last")]
    assert clock.now == 90


def test_pending_and_executed_limits():
    clock = Scheduler()
    for n in range(10_000):
        clock.schedule(0, {"id": n})
    with pytest.raises(bundle.ContractError, match="Pending limit 10000"):
        clock.schedule(0, {})
    assert len(list(clock)) == 10_000


def test_same_time_runaway():
    clock = Scheduler()
    clock.schedule(0, "again")
    with pytest.raises(bundle.ContractError, match="last valid event 10000"):
        for _, message in clock:
            clock.schedule(clock.now, message)
    assert clock.executed == 10_000


def test_exact_run_limit():
    scenario = bundle.load_scenario(EXAMPLE)
    scenario["rates_cents"] = [30000] * 9996
    assert len(booking.run(scenario)["events"]) == 10_000
    scenario["rates_cents"].append(30000)
    with pytest.raises(bundle.ContractError, match="last valid event 10000"):
        booking.run(scenario)


def test_incremental_size_includes_metadata_checks_and_utf8(monkeypatch):
    scenario = bundle.load_scenario(EXAMPLE)
    run = booking.run(scenario, label="é")
    # Lower the budget to exercise the exact boundary with the whole example.
    size = len(bundle.canonical(run))
    monkeypatch.setattr(bundle, "MAX_BYTES", size)
    assert booking.run(scenario, label="é") == run
    monkeypatch.setattr(bundle, "MAX_BYTES", size - 1)
    with pytest.raises(bundle.ContractError, match="last valid event 31"):
        booking.run(scenario, label="é")
