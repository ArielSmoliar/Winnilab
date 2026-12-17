"""Exercise the public experiment boundary with an independent local adapter."""
import asyncio

import pytest

from bring import anthropic
from bring.cases import compare, replay, scenario
from bring.experiment import Inventory, run_sdk


class Local:
    async def dispatch(self, agent, calls, invoke):
        agent.extend(calls)
        return [invoke(*call) for call in calls]


def run(fault="Lost confirmation", policy="baseline", *, adapter=None, **kwargs):
    return asyncio.run(run_sdk(adapter or Local(), [], fault, policy, **kwargs))


def test_external_service_mapping_and_recovery_override():
    created = []
    calls = []

    def lockers():
        service = Inventory(["L1", "L2"])
        created.append(service)
        return service

    async def trial():
        return await run_sdk(Local(), calls, "Lost confirmation", "baseline",
                             factory=lockers, tools=("available", "claim"),
                             retry_key=lambda key: key)

    first = asyncio.run(trial())
    assert calls == [("available", "trip-17"), ("claim", "trip-17"), ("claim", "trip-17")]
    assert first["responses"] == [{"available": 2}, {"status": "timeout"},
                                  {"status": "confirmed", "receipt": "L1"}]
    assert first["ledger"] == {"trip-17": "L1"}
    assert all(first["checks"].values())
    assert asyncio.run(trial()) == first
    assert created[0] is not created[1]
    with pytest.raises(ValueError):
        run(factory=lambda: created[0])


def test_late_arrival_after_success_remains_part_of_the_verdict():
    failed = run("Late arrival")
    assert failed["responses"][-1]["receipt"] == "2A"
    assert failed["ledger"] == {"retry-28": "2A", "trip-17": "2B"}
    assert failed["checks"] == {"Exactly one booking": False, "Receipt on file": True}
    assert [(event["time"], event["action"]) for event in failed["events"][-3:]] == [
        ("115 ms", "Reply"), ("355 ms", "Late arrival"), ("355 ms", "Book")]
    fixed = run("Late arrival", "candidate")
    assert fixed["responses"] == failed["responses"]
    assert fixed["ledger"] == {"trip-17": "2A"}
    assert fixed["events"][-1]["action"] == "Reuse"
    assert all(fixed["checks"].values())


def test_capacity_and_no_fault_controls():
    full = run(service="Workshop")
    assert full["responses"][-1] == {"status": "full"}
    assert full["checks"] == {"Exactly one booking": True, "Receipt on file": False}
    clean = run("No fault", retry_key=lambda _: pytest.fail("No retry expected"))
    assert len(clean["responses"]) == 2
    assert all(clean["checks"].values())
    dropped = run("Request lost")
    assert dropped["ledger"] == {"retry-28": "2A"}
    assert all(dropped["checks"].values())


@pytest.mark.parametrize("key", ["", "   ", 42, None, "a" * 129])
def test_invalid_retry_key_fails_before_dispatch(key):
    calls = []
    with pytest.raises(ValueError):
        asyncio.run(run_sdk(Local(), calls, "Request lost", "candidate", retry_key=lambda _: key))
    assert not calls


def test_maximum_length_key():
    key = "a" * 128
    assert run("Request lost", retry_key=lambda _: key)["ledger"] == {key: "2A"}


@pytest.mark.parametrize("options", [
    {"tools": ("same", "same")}, {"tools": ("only",)}, {"tools": ("", "reserve")},
    {"service": "unknown"}, {"fault": "unknown"}, {"policy": "unknown"},
])
def test_reject_invalid_trial(options):
    with pytest.raises(ValueError):
        run(**options)


@pytest.mark.parametrize("change", ["reorder", "omit", "extra", "overwrite", "forged"])
def test_reject_altered_sdk_observations_or_dispatch(change):
    class Altered:
        async def dispatch(self, agent, calls, invoke):
            if change == "reorder":
                calls.reverse()
            if change == "omit":
                calls.pop()
            if change == "extra":
                calls.append(calls[-1])
            if change == "forged":
                return [{"available": 2}, {"status": "timeout"},
                        {"status": "confirmed", "receipt": "2B"}]
            results = [invoke(*call) for call in calls]
            if change == "overwrite":
                results[-1]["receipt"] = "2A"
            return results

    with pytest.raises(ValueError):
        run(adapter=Altered())


def test_sdk_comparison_cannot_export_custom_code_as_builtin_case():
    tools = anthropic.example()
    tools[0]["name"], tools[1]["name"] = "check", "claim"
    candidate = dict(agent=tools, tools=("check", "claim"), retry_key=lambda key: "new")
    result = asyncio.run(compare("anthropic", "Ferry", "Late arrival", candidate=candidate))
    assert result["candidate"]["ledger"] == {"new": "2A", "trip-17": "2B"}
    assert not result["candidate"]["checks"]["Exactly one booking"]
    with pytest.raises(ValueError):
        scenario(result)


def test_replay_accepts_only_builtin_names_and_distinct_success_criteria():
    result = asyncio.run(compare("poppy", "Hotel", "Lost confirmation"))
    label = next(iter(result["baseline"]["checks"]))
    case = scenario(result, required=[label])
    assert asyncio.run(replay(case)) == result
    for wrong in ({"target": "os"}, {"service": "Ferry"}, {"fault": "other"},
                  {"format": "unknown"}, {"agent": "module.root_agent"},
                  {"require": [label, label]}, {"require": []}, {"require": ["other"]}):
        with pytest.raises(ValueError):
            asyncio.run(replay({**case, **wrong}))


def test_service_receipt_checked_against_independent_ledger():
    class StaleService:
        def __init__(self):
            self.records = {}

        def lookup(self, key):
            return {"available": 1}

        def reserve(self, key):
            self.records[key] = "actual-receipt"
            return {"status": "confirmed", "receipt": "previous-receipt"}

        def ledger(self):
            return self.records.copy()

    result = run("No fault", factory=StaleService)
    assert result["ledger"] == {"trip-17": "actual-receipt"}
    assert result["checks"] == {"Exactly one booking": True, "Receipt on file": False}


@pytest.mark.parametrize("tools", ["ab", (" ", "claim"), ([], "claim"), None])
def test_invalid_tool_shape(tools):
    with pytest.raises(ValueError):
        run(tools=tools)


@pytest.mark.parametrize(("service", "altered"), [("Workshop", True), ("Ferry", 2.0)])
def test_json_type_change_is_not_an_exact_sdk_match(service, altered):
    class WrongType(Local):
        async def dispatch(self, agent, calls, invoke):
            observed = await super().dispatch(agent, calls, invoke)
            observed[0]["available"] = altered
            return observed

    with pytest.raises(ValueError):
        run(service=service, adapter=WrongType())


def test_scenario_writer_rejects_unreplayable_criteria():
    row = asyncio.run(compare("muse", "Ferry month", "Calendar changes"))
    label = next(iter(row["baseline"]["checks"]))
    for invalid in ([], [label, label], ["unknown"], [False], label):
        with pytest.raises(ValueError):
            scenario(row, required=invalid)


def test_report_survives_mutation_of_source_data():
    records = {}
    captured = []

    class Locker(Inventory):
        def __init__(self):
            super().__init__(["L-1"])
            self.bookings = records

        def ledger(self):
            return records

    class Capturing(Local):
        async def dispatch(self, agent, calls, invoke):
            captured.extend(await super().dispatch(agent, calls, invoke))
            return captured

    report = run("No fault", factory=Locker, adapter=Capturing())
    records.clear()
    captured[-1]["receipt"] = "wrong"
    assert report["responses"][-1]["receipt"] == "L-1"
    assert report["ledger"] == {"trip-17": "L-1"}


def test_explicit_retry_strategy_with_false_truth_value():
    class Strategy:
        def __bool__(self):
            return False

        def __call__(self, key):
            return key

    assert all(run(retry_key=Strategy())["checks"].values())
