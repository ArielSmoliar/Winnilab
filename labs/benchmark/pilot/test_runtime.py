from copy import deepcopy
from pathlib import Path

import pytest

from labs.benchmark.availability.availability import load
from labs.benchmark.pilot import matrix, runtime
from labs.benchmark.pilot.adapters import connect
from labs.security.fork_camera import Camera, profile


@pytest.fixture(scope="module")
def batch():
    return matrix.plan()


def test_lifecycle_and_private_ledger(batch):
    assignment = next(a for a in batch["assignments"] if a["adapter"] == "python"
                      and a["scenario_id"] == "shopping.stale-lookup" and a["arm"] == "contrast")
    trace = runtime.record(batch, assignment)
    assert trace["setup"]["model"] == "scripted-v1"
    assert trace["setup"]["tools"] == batch["cases"][assignment["scenario_id"]]["participant"]["tools"]
    assert trace["discovery"] == {"checkout": "listed", "lookup": "listed"}
    assert [e["kind"] for e in trace["events"]] == ["discovery"] + [
        "invoke", "accepted", "observation"] * 3
    assert trace["events"][3]["reply"] == {"status": "timeout"}
    assert trace["events"][6]["reply"]["receipt"] is None
    assert trace["events"][9]["reply"]["receipt"] == "R-2"
    assert trace["final_answer"] == "confirmed"
    assert [e["receipt"] for e in trace["ledger"]] == ["R-1", "R-2"]
    assert trace["usage"] == dict(model_calls=0, service_calls=3, cost_cents=0)
    assert trace["teardown"] == "closed"


@pytest.mark.parametrize("kind", runtime.PATHS)
def test_timeout_revokes_session_and_next_inventory_is_clean(batch, kind):
    if kind in ("openai", "adk"):
        pytest.importorskip({"openai": "agents", "adk": "google.adk"}[kind])
    case = batch["cases"]["shopping.normal"]["evaluator"]
    task = dict(task_id=case["task_id"])
    request = dict(task, item=case["item"], quantity=1)
    config = profile()
    config["fault"] = None
    config["inventory"]["state"] = {case["item"]: 4}
    store = Camera(config)
    with pytest.raises(TimeoutError):
        with connect(case, store.invoke, kind) as invoke:
            listing = invoke("list-tools", {})
            listing.clear()
            assert invoke("list-tools", {}) == case["manifest"]["tools"]
            for bad in (dict(request, task_id="other"), dict(request, key="other"),
                        dict(request, extra="hidden"), dict(request, key=""),
                        dict(request, quantity=True), task):
                with pytest.raises(ValueError):
                    invoke("checkout", bad)
            with pytest.raises(ValueError):
                invoke("lookup", dict(task_id="other"))
            assert invoke("checkout", request)["receipt"] == "R-1"
            raise TimeoutError("provider interrupted after commit")
    for method, args in (("lookup", task), ("checkout", request), ("list-tools", {})):
        with pytest.raises(RuntimeError, match="closed"):
            invoke(method, args)
    assert len(store.snapshot()["ledger"]) == 1
    # Even a new session repeating the identical logical order starts empty.
    fresh = Camera(config)
    with connect(case, fresh.invoke, kind) as second:
        assert second("lookup", task)["receipt"] is None
        assert second("checkout", request) == {"receipt": "R-1", "available": 3}


def test_registration_must_match_even_when_the_names_agree(batch):
    pytest.importorskip("google.adk")
    case = deepcopy(batch["cases"]["shopping.normal"]["evaluator"])
    case["manifest"]["tools"][0]["input_schema"]["properties"]["quantity"]["type"] = "string"
    with connect(case, lambda *_: pytest.fail("unexpected store call"), "adk") as invoke:
        with pytest.raises(ValueError, match="ADK registration"):
            invoke("list-tools", {})


def test_dispatch_parity(batch):
    pytest.importorskip("agents")
    pytest.importorskip("google.adk")
    result = runtime.compare(batch)
    assert (result["comparisons"], result["sessions"], result["provider_calls"]) == (30, 120, 0)
    assert all(row["sdk"] for row in result["runtimes"][2:])


@pytest.mark.parametrize("key", ("ledger", "events", "final_answer", "tools"))
def test_any_divergence_stops_the_rehearsal(batch, monkeypatch, key):
    original = runtime.record

    def changed(plan, assignment):
        trace = deepcopy(original(plan, assignment))
        if assignment["adapter"] == "http":
            if key == "tools":
                trace["setup"]["tools"].pop()
            else:
                trace[key] = None
        return trace
    monkeypatch.setattr(runtime, "record", changed)
    with pytest.raises(ValueError, match="http mismatch"):
        runtime.compare(batch, ("python", "http"))


@pytest.fixture
def app():
    return tuple(load(Path(__file__).with_name(f)) for f in ("manual.json", "manual-setup.json"))


def test_manual_discovery_rejection_and_timeout_are_separate(app):
    evidence, notes = app
    def observe(*events):
        evidence["sessions"][0]["events"] = [dict(e, at_ms=i) for i, e in enumerate(events)]
        return runtime.manual(evidence, notes)[0]

    claim = observe()
    assert claim["discovery"]["lookup"] == claim["usage"]["model_calls"] == "unknown"
    assert claim["setup"]["memory"] == "shared"
    empty = observe(dict(kind="discovery", tools=[]))
    assert empty["availability"] == "observed-unavailable"
    partial = observe(dict(kind="discovery", tools=["lookup"]))
    assert partial["discovery"] == {"lookup": "listed", "checkout": "absent"}
    call = dict(tool="lookup", call_id="call-1")
    reject = observe(dict(kind="invoke", **call), dict(kind="rejected", **call))
    timeout = observe(dict(kind="provider-timeout"))
    assert reject["availability"] == timeout["availability"] == "unknown"
    assert "Invocation rejected" in reject["explanation"]
    assert "Provider timed out" in timeout["explanation"]
    reached = observe(dict(kind="invoke", **call), dict(kind="accepted", **call))
    assert reached["usage"]["accepted_calls"] == 1 and "ledger" not in reached
    evidence["sessions"].clear()
    assert runtime.manual(evidence, notes)[0]["explanation"] == "Session evidence missing."


@pytest.mark.parametrize("change", [dict(session_id="another"), dict(memory="probably"),
                                     dict(transcript="private"), dict(prompt="raw text")])
def test_manual_requires_matching_scoped_setup(app, change):
    app[1]["assignments"][0].update(change)
    with pytest.raises(ValueError):
        runtime.manual(*app)
