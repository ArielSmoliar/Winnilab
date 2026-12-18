"""Fork acceptance for frozen service state and local decision functions."""
from copy import deepcopy
from hashlib import sha256

import pytest
from winnilab import bundle

from bring import forking, runner


def example(count=3):
    service = runner.example()["service"]
    service["state"]["camera"] = count + 1
    return dict(
        service=service, read="find_order", write="checkout", recording=None,
        fault=dict(kind="lost_reply", operation="checkout", attempt=2),
        orders=[dict(key=f"order_{i}", item="camera", qty=1, policy="retry")
                for i in range(count)])


@pytest.mark.parametrize("fault", ["lost_reply", "stale_read", None])
def test_every_checkpoint_matches_a_fresh_execution(fault):
    case = example()
    if fault == "stale_read":
        case["fault"].update(kind="stale_read", operation=case["read"])
    if fault is None:
        case["fault"] = None
    parent = forking.run(case)
    assert len(parent["checkpoints"]) == 2 * len(case["orders"])
    before = bundle.canonical(parent)
    for checkpoint, snapshot in parent["checkpoints"].items():
        stop = snapshot["operation_count"]
        for policy in forking.POLICIES:
            corrected = deepcopy(case)
            corrected["orders"][snapshot["agent"]["index"]]["policy"] = policy
            child = forking.fork(parent, checkpoint, policy)
            assert child["operations"][:stop] == parent["operations"][:stop]
            assert child["checkpoints"][checkpoint] == snapshot
            assert bundle.canonical(child) == bundle.canonical(forking.run(corrected))
            assert child == forking.verify(child)
            if policy == "retry":
                assert bundle.canonical(child) == before
            if fault and checkpoint == "order_1:checked" and policy == "stop":
                assert child["verdict"] == ("fail" if fault == "lost_reply" else "pass")
    assert bundle.canonical(parent) == before


def test_stateful_callback_and_checkpoint_isolation():
    case = example()
    exported = []

    def remember(view):
        # The next decision can depend on the earlier order, even after restoration.
        keys = view["memory"].get("keys", []) + [view["order"]["key"]]
        memory = {"keys": keys}
        exported.append(memory)
        return {"memory": memory, "decision": "recover" if len(keys) == 2 else "retry"}

    registry = {"remember": remember}
    for order in case["orders"]:
        order["policy"] = "remember"
    original = forking.run(case, policies=registry)
    assert original["verdict"] == "pass"
    assert original["checkpoints"]["order_0:checked"]["agent"]["memory"] == {}
    assert original["checkpoints"]["order_1:sent"]["agent"]["memory"] == {"keys": ["order_0"]}
    assert original["checkpoints"]["order_2:checked"]["agent"]["memory"] == {
        "keys": ["order_0", "order_1"]}
    exported[0]["keys"].append("edited")
    assert forking.verify(original, policies=registry) == original
    child = forking.fork(original, "order_1:checked", "retry", policies=registry)
    assert child["verdict"] == "fail"
    assert child["checkpoints"]["order_2:checked"]["agent"]["memory"] == {"keys": ["order_0"]}
    assert child == forking.run(child["case"], policies=registry)
    assert forking.fork(child, "order_1:sent", "remember", policies=registry) == original
    altered = deepcopy(original)
    altered["checkpoints"]["order_1:sent"]["agent"]["memory"]["keys"] = []
    del altered["digest"]
    altered["digest"] = sha256(bundle.canonical(altered)).hexdigest()
    with pytest.raises(ValueError, match="differs"):
        forking.fork(altered, "order_1:sent", "stop", policies=registry)


@pytest.mark.parametrize("bad", [
    [], True, None, 0, "unknown", {"decision": "retry"}, {"memory": {}},
    {"decision": "recover", "memory": []},
    {"decision": "recover", "memory": {"note": "é" * 2048}},
    {"decision": "recover", "memory": {"value": 3.14}},
    {"decision": "recover", "memory": {1: "not a string"}},
    {"decision": "stop", "memory": {"wrong": object()}},
])
def test_invalid_policy_return_is_rejected(bad):
    case = example()
    case["orders"][0]["policy"] = "local"
    with pytest.raises(ValueError):
        forking.run(case, policies={"local": lambda view: bad})


@pytest.mark.parametrize("invalid", [42, [], {"retry": lambda view: "stop"}, {"bad": False}])
def test_registry_requires_named_local_callbacks(invalid):
    with pytest.raises(ValueError):
        forking.run(example(), policies=invalid)


def test_untriggered_target_never_passes():
    case = example()
    case["fault"]["attempt"] = 4
    parent = forking.run(case)
    assert not parent["fired"]
    assert parent["verdict"] == "inconclusive"
    assert forking.fork(parent, "order_0:checked", "recover")["verdict"] == "inconclusive"


def test_unavailable_model_input_stops_even_when_stock_matches():
    case = example(1)
    case["fault"] = None
    case["recording"] = {
        "call": {"operation": "model.summary", "request": {"receipts": ["R-1", None]}},
        "response": "Unreachable"}
    report = forking.run(case)
    assert report["response"] is report["operations"][-1]["response"] is None
    assert report["mismatches"] == ["request.receipts[1]"]
    assert report["verdict"] == "stopped"
    assert forking.verify(report) == report


@pytest.mark.parametrize("change", [
    {"write": None}, {"read": "checkout"}, {"service": []}, {"write": "unavailable"},
    {"recording": {}}, {"recording": {"call": {"operation": "provider"}, "response": "x"}},
    {"fault": {}}, {"orders": []}, {"policy": "recover"}, {"orders": [None]},
])
def test_reject_case_errors(change):
    with pytest.raises(ValueError):
        forking.run(example() | change)


@pytest.mark.parametrize("change", [
    {"key": "bad:retry"}, {"key": "order_1"}, {"key": 2}, {"qty": True},
    {"key": "a"*65}, {"qty": -1}, {"qty": 0}, {"qty": 3}, {"item": "missing"},
    {"policy": "os.system"}, {"secret": "rejected"},
])
def test_reject_bad_order(change):
    case = example()
    case["orders"][0].update(change)
    with pytest.raises(ValueError):
        forking.run(case)


def test_upper_bound_and_report_limit(monkeypatch):
    case = example(10)
    report = forking.run(case)
    assert len(report["checkpoints"]) == 20
    assert report == forking.fork(report, "order_9:sent", "retry")
    with pytest.raises(ValueError):
        forking.run(example(11))
    monkeypatch.setattr(bundle, "MAX_BYTES", len(bundle.canonical(report)) - 1)
    with pytest.raises(ValueError, match="16 MiB"):
        forking.run(case)
