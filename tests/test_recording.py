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
