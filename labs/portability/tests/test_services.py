"""Contract tests for local models. The adapter tests exercise actual ADK dispatch."""
import json

import pytest

from winnilab_lab.services import Ferry, Simulation, Workshop


def run(service, policy, fault):
    simulation = Simulation(service, policy, fault)
    reply = simulation.reserve(simulation.key_for(1))
    if reply["status"] == "timeout":
        assert reply == {"status": "timeout", "receipt": None}
        reply = simulation.reserve(simulation.key_for(2))
    return reply, simulation.report()


@pytest.mark.parametrize("service,first_id", [("ferry", "2A"), ("workshop", "W-01")])
@pytest.mark.parametrize("policy", ["local", "shared"])
@pytest.mark.parametrize("fault", ["none", "before", "after"])
def test_inventory_and_caller_outcomes(service, first_id, policy, fault):
    result, report = run(service, policy, fault)
    assert json.loads(json.dumps(report)) == report
    assert run(service, policy, fault) == (result, report)
    assert report["service"] == service
    assert report["policy"] == policy
    assert report["fault"] == fault
    assert report["attempts"] == (1 if fault == "none" else 2)
    assert report["calls"] == (2 if fault == "after" else 1)

    lost = fault == "after" and policy == "local"
    assert report["status"] == ("fail" if lost else "pass")
    key = "k-28" if fault == "before" and policy == "local" else "k-17"
    expected = [{"id": first_id, "key": key}]
    receipt = first_id
    if lost and service == "ferry":
        expected.append({"id": "2B", "key": "k-28"})
        receipt = "2B"
    if lost and service == "workshop":
        receipt = None
    assert report["ledger"] == expected
    assert report["receipt"] == receipt
    assert result == {"status": "confirmed" if receipt else "unavailable", "receipt": receipt}

    events = report["events"]
    assert [e["id"] for e in events] == list(range(1, len(events) + 1))
    assert events == sorted(events, key=lambda e: e["at_ms"])
    assert all(e["source"] in {"adk", "service", "simulation"} for e in events)
    calls = [e for e in events if e["source"] == "adk"]
    assert [e["attempt"] for e in calls] == list(range(1, report["attempts"] + 1))
    assert all(e["operation"] == "reserve.call" for e in calls)
    effects = [e for e in events if e["source"] == "service"]
    assert len(effects) == report["calls"]
    assert effects[0]["attempt"] == (2 if fault == "before" else 1)
    assert [e["key"] for e in effects if e["operation"] == "commit"] == [r["key"] for r in expected]
    if fault == "after":
        expected_effect = "commit" if service == "ferry" else "unavailable"
        assert effects[1]["operation"] == (expected_effect if lost else "reuse")
    assert sum(e["operation"] == "receipt.save" for e in events) == int(receipt is not None)
    if fault != "none":
        timeout, = [e for e in events if e["operation"] == "timeout"]
        recovery, = [e for e in events if e["operation"] == "recovery.start"]
        assert recovery["at_ms"] == calls[1]["at_ms"] == timeout["at_ms"] + 2000
        assert recovery["id"] < calls[1]["id"]
    else:
        assert not any(e["operation"] in ("timeout", "recovery.start") for e in events)


@pytest.mark.parametrize("inventory,resources", [(Ferry, ["2A", "2B"]), (Workshop, ["W-01"])])
def test_full_service_can_still_return_existing_reservation(inventory, resources):
    service = inventory()
    for resource in resources:
        assert service.reserve("key-" + resource) == ("commit", resource)
    assert service.reserve("new-key") == ("unavailable", None)
    assert service.reserve("key-" + resources[0]) == ("reuse", resources[0])
    assert len(service.ledger()) == len(resources)


def test_only_explicit_keys_reach_service_and_retry_requires_adapter():
    simulation = Simulation("workshop", "local", "after")
    assert simulation.reserve("opaque") == {"status": "timeout", "receipt": None}
    snapshot = simulation.report()
    assert snapshot["attempts"] == 1 and snapshot["calls"] == 1
    assert snapshot["ledger"] == [{"key": "opaque", "id": "W-01"}]
    assert snapshot["receipt"] is None and snapshot["status"] == "fail"
    assert snapshot["events"][-1]["operation"] == "timeout"
    snapshot["events"].clear()
    snapshot["ledger"].clear()
    assert simulation.reserve("opaque") == {"status": "confirmed", "receipt": "W-01"}
    assert simulation.report()["status"] == "pass"
    assert simulation.report()["events"][0]["key"] == "opaque"
    with pytest.raises(ValueError):
        simulation.reserve("third")


def test_reject_invalid_attempts_and_keys_before_dispatch():
    simulation = Simulation("ferry", "shared", "none")
    for attempt in (True, 0, 3, "1"):
        with pytest.raises(ValueError):
            simulation.key_for(attempt)
    for key in ("", " ", "a" * 257, None, 2):
        with pytest.raises(ValueError):
            simulation.reserve(key)
    assert simulation.report()["events"] == []
    simulation.reserve("custom")
    with pytest.raises(ValueError):
        simulation.reserve("second")


@pytest.mark.parametrize("configuration", [
    ("module:other", "local", "none"), ("workshop", "unknown", "after"), ("ferry", "shared", "bad")
])
def test_only_known_configurations(configuration):
    with pytest.raises(ValueError):
        Simulation(*configuration)
