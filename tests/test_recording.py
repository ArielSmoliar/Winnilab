from pathlib import Path
import socket

import pytest

from winnilab import bundle, recording

EXAMPLE = Path(__file__).parents[1] / "examples/booking"


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("playback attempted network access")
    for name in ("socket", "getaddrinfo", "create_connection"):
        monkeypatch.setattr(socket, name, forbidden)


def test_exact_and_missing():
    records = recording.load(EXAMPLE / "recordings.json")
    call = recording.planner_call(bundle.load_scenario(EXAMPLE / "scenario.json")["request"])
    assert recording.play(records, 0, dict(reversed(call.items())), 2) == {
        "action": "watch", "confirm_key": False}
    with pytest.raises(bundle.ContractError, match="Event 2 recording missing"):
        recording.play([], 0, call, 2)


@pytest.mark.parametrize("path,value", [
    ("component", "other"), ("operation", "other"), ("occurrence", True),
    ("request.prompt", "other"), ("request.hotel", "other"), ("settings.model", "other"),
    ("settings.temperature", False),
])
def test_mismatch(path, value):
    records = recording.load(EXAMPLE / "recordings.json")
    call = recording.planner_call(bundle.load_scenario(EXAMPLE / "scenario.json")["request"])
    parts = path.split(".")
    obj = call if len(parts) == 1 else call[parts[0]]
    obj[parts[-1]] = value
    with pytest.raises(bundle.ContractError, match=f"Event 2 recording mismatch at {path}"):
        recording.play(records, 0, call, 2)


def test_changed_handoff_key():
    records = recording.load(Path(__file__).parent / "fixtures/confirm-key.json")
    assert recording.play(records, 1, recording.confirmation_call(None), 7)["action"] == "continue"
    with pytest.raises(bundle.ContractError, match=r"Event 7 recording mismatch at request.key"):
        recording.play(records, 1, recording.confirmation_call("secret"), 7)


def test_reviewed_capture_and_offline_forks():
    from winnilab import booking
    records = recording.load(EXAMPLE / "recordings-real.json")
    assert len(records) == 1 and records[0]["source"] == "model"
    scenario = bundle.load_scenario(EXAMPLE / "scenario.json")
    parent = booking.run(scenario, recordings=records)
    assert parent["events"][1]["provenance"] == "recorded"
    assert parent["events"][1]["input"]["settings"]["model"] == recording.MODEL
    assert booking.fork(parent, "local")["behavior_digest"] == parent["behavior_digest"]
    assert booking.fork(parent, "shared")["checks"]["status"] == "pass"


@pytest.mark.parametrize("path,value,expected", [
    ("source", "synthetic", "mismatch"),
    ("call.settings.temperature", 1, "settings.temperature"),
    ("call.request.messages.0.content", "other", "request.messages"),
    ("response.confirm_key", True, "reviewed fixture"),
])
def test_real_capture_mutation_blocks(path, value, expected):
    from winnilab import booking
    records = recording.load(EXAMPLE / "recordings-real.json")
    target = records[0]
    *parents, key = path.split(".")
    for parent in parents:
        target = target[int(parent)] if isinstance(target, list) else target[parent]
    target[key] = value
    with pytest.raises(bundle.ContractError, match=expected):
        booking.run(bundle.load_scenario(EXAMPLE / "scenario.json"), recordings=records)
