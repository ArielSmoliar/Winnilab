from copy import deepcopy
from pathlib import Path

import pytest

from winnilab import booking, bundle, recording

EXAMPLE = Path(__file__).parents[1] / "examples/booking"
CONFIRM = Path(__file__).parent / "fixtures/confirm-key.json"


def simulate(records=EXAMPLE / "recordings.json", **changes):
    scenario = bundle.load_scenario(EXAMPLE / "scenario.json") | changes
    return booking.run(scenario, recordings=recording.load(records))


@pytest.mark.parametrize("policy", ["local", "shared"])
@pytest.mark.parametrize("fault", ["before", "after", "none"])
def test_restore_matches_fresh_and_stands_alone(tmp_path, policy, fault):
    parent = simulate(fault=fault)
    original = bundle.canonical(parent)
    child = booking.fork(parent, policy)
    assert bundle.canonical(parent) == original
    assert child["lineage"] == {"policy": policy, "checkpoint_id": "before-handoff",
                                "parent_digest": parent["integrity_digest"]}
    assert child["checkpoint"] == parent["checkpoint"]
    assert child["behavior_digest"] == simulate(policy=policy, fault=fault)["behavior_digest"]
    if policy == "local":
        assert child["behavior_digest"] == parent["behavior_digest"]
    elif fault == "after":
        assert child["checks"]["status"] == "pass"
        assert [e["output"]["id"] for e in child["events"] if e["operation"] == "commit"] == [
            "HH-831", "HH-831"]
    assert child["events"][:5] == [dict(e, provenance="inherited") for e in parent["events"][:5]]
    dest = tmp_path / "child.json"
    dest.write_bytes(bundle.canonical(child))
    assert bundle.load_bundle(dest, execute=True) == child
    child["checkpoint"]["queue"].clear()
    child["events"][0]["input"].clear()
    child["recordings"].clear()
    assert bundle.canonical(parent) == original


def test_restore_consumes_only_suffix_and_recomputes_hotel(monkeypatch):
    parent = simulate(CONFIRM)
    original = bundle.canonical(parent)
    slots, keys = [], []
    play, reserve = recording.play, booking._reserve

    def playback(records, position, call, event):
        slots.append((position, event))
        return play(records, position, call, event)

    def hotel(rooms, key, price):
        keys.append(key)
        return reserve(rooms, key, price)

    monkeypatch.setattr(recording, "play", playback)
    monkeypatch.setattr(booking, "_reserve", hotel)
    booking.fork(parent, "local")
    assert slots == [(1, 7)]
    assert keys == ["worker-A", "worker-B"]
    with pytest.raises(bundle.ContractError, match=r"Event 7 recording mismatch at request.key"):
        booking.fork(parent, "shared")
    # Each request verifies the unchanged suffix before trying a new policy.
    assert slots == [(1, 7)] * 3
    assert keys == ["worker-A", "worker-B"] * 2
    assert bundle.canonical(parent) == original


def rehash(b):
    b["behavior_digest"] = bundle.behavior_digest(b)
    b["integrity_digest"] = bundle.integrity_digest(b)


@pytest.mark.parametrize("path,value", [
    (("queue", 0, "at_ms"), 0), (("queue", 1, "parents"), [1]),
    (("queue", 0, "input", "key"), "other"), (("queue",), []),
    (("rng", "position"), False), (("fault",), "none"), (("state", "worker"), "worker-A"),
    (("recording_cursor",), True), (("clock_ms",), 42), (("next_seq",), 3),
    (("prefix_digest",), "0" * 64), (("event",), 7), (("version",), 2), (("id",), "later")
])
def test_rehashed_checkpoint_tampering(path, value):
    run = simulate()
    target = run["checkpoint"]
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    rehash(run)
    with pytest.raises(bundle.ContractError, match="checkpoint"):
        booking.fork(run, "shared")


def test_reject_changed_prefix_recording_and_lineage():
    parent = simulate()
    assert len(parent["events"]) == 33
    assert parent["events"][1]["provenance"] == "recorded"
    assert parent["checkpoint"]["event"] == 6
    assert parent["events"][5]["operation"] == "watch.create"
    child = booking.fork(parent, "shared")
    child["lineage"]["policy"] = "local"
    rehash(child)
    with pytest.raises(bundle.ContractError, match="lineage"):
        bundle.validate_bundle(child)
    mutated = deepcopy(parent)
    mutated["recordings"][0]["call"]["settings"]["temperature"] = 1
    rehash(mutated)
    with pytest.raises(bundle.ContractError, match="settings.temperature"):
        booking.fork(mutated, "shared")
    parent["events"][2]["output"]["rate_cents"] = 200
    rehash(parent)
    with pytest.raises(bundle.ContractError, match="event 3"):
        booking.fork(parent, "local")


def test_fork_requires_supported_original_and_policy():
    parent = simulate()
    for source, policy in [(booking.run(parent["scenario"]), "shared"),
                           (parent, "unknown"), (booking.fork(parent, "local"), "shared")]:
        with pytest.raises(bundle.ContractError):
            booking.fork(source, policy)
    parent["components"]["booking"] = "other"
    rehash(parent)
    assert bundle.validate_bundle(parent) == parent
    with pytest.raises(bundle.ContractError, match="inspect only"):
        booking.fork(parent, "shared")
