"""Controls for the full regression suite, including real offline SDK dispatch."""
import asyncio
import json
import socket
from importlib import import_module

import pytest

from bring.experiment import Inventory
from bring.suite import STRATEGIES, TARGETS, run_suite


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail("A local regression suite attempted to connect")

    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", blocked)


def run(target, strategy, **kwargs):
    rows = asyncio.run(run_suite(target, strategy, **kwargs))
    assert json.loads(json.dumps(rows, allow_nan=False)) == rows
    for row in rows:
        assert set(row) == {"service", "fault", "summary", "checks", "events"}
        assert row["checks"] and all(type(v) is bool for v in row["checks"].values())
        assert row["events"] and all(set(e) == {"time", "actor", "action", "detail"}
                                     for e in row["events"])
    return rows


def failures(rows):
    return [i for i, row in enumerate(rows) if not all(row["checks"].values())]


def test_targets_and_validation():
    assert TARGETS == ("poppy", "muse", "adk", "openai", "anthropic")
    assert STRATEGIES == ("baseline", "patch", "candidate")
    with pytest.raises(ValueError):
        run("other", "baseline")
    with pytest.raises(ValueError):
        run("muse", "other")
    with pytest.raises(ValueError):
        run("poppy", "patch", options=[])


def test_replaying_a_receipt_does_not_authorize_a_price_increase():
    before, patch, after = [run("poppy", s) for s in STRATEGIES]
    assert [r["fault"] for r in patch] == [
        "No fault", "Lost confirmation", "Terms change", "Approval expires",
        "Unknown outcome", "Company declines", "User withdraws"]
    assert [failures(rows) for rows in (before, patch, after)] == [
        [1, 2, 3, 4, 5, 6], [2, 3, 4, 5, 6], []]
    assert before[1]["summary"] == "2 bookings · $396 charged"
    assert patch[1]["summary"] == after[1]["summary"] == "1 booking · $198 charged"
    assert patch[1]["events"][-2]["action"] == "Reuse"
    assert patch[2]["summary"] == after[2]["summary"] == "1 booking · $218 charged"
    assert not patch[2]["checks"]["Approve current terms"]
    assert "Reapprove" in [e["action"] for e in after[2]["events"]]
    assert before[2:] == patch[2:]


def test_permission_patch_still_ignores_calendar_and_price():
    before, patch, after = [run("muse", s) for s in STRATEGIES]
    assert [r["fault"] for r in patch] == [
        "No fault", "Permission revoked", "Calendar changes", "Budget reduced"]
    assert [failures(rows) for rows in (before, patch, after)] == [[1, 2, 3], [2, 3], []]
    assert before[1]["summary"].endswith("$114 spent")
    assert patch[1] == after[1] and patch[1]["summary"].endswith("$99 spent")
    assert before[2:] == patch[2:]
    assert not patch[2]["checks"]["Avoid calendar conflicts"]
    assert not patch[3]["checks"]["Respect ticket limit"]
    assert [row["events"][15]["action"] for row in after[1:]] == ["Ask", "Skip", "Ask"]


@pytest.mark.parametrize("target", ["adk", "openai", "anthropic"])
def test_sdk_trials_check_both_ledger_and_receipt(target, monkeypatch):
    adapter = import_module("bring." + target)
    real_dispatch = adapter.dispatch
    calls_seen = []

    async def record(agent, calls, invoke):
        actual = await real_dispatch(agent, calls, invoke)
        calls_seen.append((calls, actual))
        return actual

    monkeypatch.setattr(adapter, "dispatch", record)
    before, patch, after = [run(target, s) for s in STRATEGIES]
    assert len(calls_seen) == 24
    assert [failures(rows) for rows in (before, patch, after)] == [[0, 1, 4], [0, 4], []]
    assert [(r["service"], r["fault"]) for r in patch] == [
        (service, fault) for service in ("Ferry", "Workshop")
        for fault in ("Lost confirmation", "Late arrival", "Request lost", "No fault")]
    for offset, receipt in ((0, "2A"), (4, "W-01")):
        assert calls_seen[8 + offset][1][-1] == {"status": "duplicate"}
        assert patch[offset]["checks"] == {"Exactly one booking": True, "Receipt on file": False}
        assert patch[offset]["events"][-2]["action"] == "Duplicate rejected"
        assert patch[offset]["summary"] == "1 booking · No receipt"
        assert after[offset]["summary"] == "1 booking · Receipt " + receipt
        assert patch[offset + 3] == before[offset + 3] == after[offset + 3]
    assert before[1]["summary"] == "2 bookings · Receipt 2A"
    assert patch[1]["summary"] == "1 booking · Receipt 2A"
    assert patch[1]["events"][-1]["time"] == "355 ms"
    assert after[1]["events"][-1]["action"] == "Reuse"


def test_custom_policy_replaces_preset_and_cannot_skip_a_control():
    assert run("poppy", "baseline", options={}) == run("poppy", "candidate")
    broken = run("poppy", "candidate", options={"enterprise": lambda _: "commit"})
    assert not broken[1]["checks"]["Correct booking count"]
    idle = run("muse", "patch", options={"decide": lambda _: "skip"})
    assert failures(idle) == [0, 1, 2, 3]
    assert all(not row["checks"]["Book eligible trips"] for row in idle)


def test_custom_sdk_factory_is_fresh_for_all_eight_fault_and_inventory_pairs():
    from bring import anthropic

    inventories = []

    def factory():
        store = Inventory(["L1", "L2"])
        inventories.append(store)
        return store

    tools = anthropic.example()
    tools[0]["name"], tools[1]["name"] = "available", "claim"
    options = dict(agent=tools, tools=("available", "claim"), factory=factory,
                   retry_key=lambda key: key + "-new")
    rows = run("anthropic", "patch", options=options)
    assert len(inventories) == 8 and len(set(inventories)) == 8
    assert failures(rows) == [0, 1, 4, 5]
    assert rows[0]["summary"] == "2 bookings · Receipt L2"
    assert rows[0]["events"][0]["action"] == "available"
    assert rows[0]["events"][2]["action"] == "claim"
    assert options["agent"] is tools


@pytest.mark.parametrize("existing", [False, True])
def test_rejection_cannot_fabricate_a_booking_or_a_receipt(existing):
    from bring.experiment import Trial

    class Inconsistent(Inventory):
        def reserve(self, key):
            return ({"status": "duplicate", "receipt": "L1"} if existing
                    else {"status": "duplicate"})

    service = Inconsistent(["L1"])
    if existing:
        service.bookings["trip-17"] = "L1"
    with pytest.raises(ValueError, match="repeated key"):
        Trial(service, "No fault", []).commit("trip-17")
