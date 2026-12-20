import re

import pytest

from labs.benchmark.availability.availability import HERE, JOIN, load, report, unique_fields


def test_reconciled():
    data = load(HERE / "twelve.json")
    data["sessions"].reverse()
    out = report(data)
    assert out == load(HERE / "sample.json")
    assert out["verified"] == out["service_reach"] == {
        "numerator": 4, "denominator": 12, "rate": 1 / 3,
    }
    assert out["zero_calls"] == out["states"]["unknown"] == 8
    assert all(r["claim"] == "missing-tools" and r["zero_call_explanation"]
               for r in out["rows"][4:])


def test_states():
    rows = report(load(HERE / "states.json"))["rows"]
    assert [r["availability"] for r in rows] == [
        "observed-available", "observed-unavailable", "partial", "unknown",
        "unknown", "observed-available", "unknown", "unknown", "unknown",
    ]
    for row, fragment in zip(rows[1:], [
        "0/2", "1/2", "Provider timed out", "Discovery failed",
        "stopped voluntarily", "Connector failed", "Invocation rejected",
        "No verified in-session catalogue",
    ], strict=True):
        assert fragment in row["zero_call_explanation"]


def test_accepted_without_discovery_and_missing_session():
    data = load(HERE / "twelve.json")
    data["sessions"][0]["events"].pop(0)
    data["sessions"].pop(1)
    out = report(data)
    assert out["rows"][0]["availability"] == "partial"
    assert out["rows"][1]["availability"] == "unknown"
    assert out["service_reach"]["numerator"] == 3
    assert out["assigned"] == 12
    data.update(assignments=[], sessions=[])
    assert report(data)["verified"]["rate"] is None


@pytest.mark.parametrize("group", ["assignments", "sessions"])
@pytest.mark.parametrize("key", JOIN[:3])
def test_identity(group, key):
    data = load(HERE / "twelve.json")
    first, second = data[group][:2]
    first[key] = second[key]
    with pytest.raises(ValueError):
        report(data)
    del first[key]
    with pytest.raises(ValueError):
        report(data)


@pytest.mark.parametrize("key", JOIN)
def test_join(key):
    data = load(HERE / "states.json")
    data["sessions"][0][key] = "different"
    with pytest.raises(ValueError):
        report(data)


@pytest.mark.parametrize("patch", [
    {"at_ms": -1}, {"at_ms": False}, {"tool": "lookup"}, {"call_id": "c2"},
    {"token": "secret"}, {"tool": "https://invalid/"}, {"message": "private"},
    {"kind": "something-else"},
])
def test_reject_bad_event(patch):
    data = load(HERE / "states.json")
    data["sessions"][0]["events"][2].update(patch)
    with pytest.raises(ValueError):
        report(data)


def test_no_duplicate_fields():
    with pytest.raises(ValueError):
        unique_fields([("assignment_id", "a"), ("assignment_id", "b")])


def test_public_inputs_only_contain_known_synthetic_values():
    # Even a valid slug could encode private material. Limit the committed corpus.
    allowed = {
        "winnilab-availability/1", "scripted-v1", "store-v1", "lookup", "checkout",
        "none", "missing-tools", "discovery", "invoke", "accepted", "c1",
        "provider-timeout", "rejected", "connector-error", "voluntary-stop",
        "discovery-error", "external-probe",
    }

    def check(value):
        if isinstance(value, dict):
            for child in value.values():
                check(child)
        elif isinstance(value, list):
            for child in value:
                check(child)
        elif isinstance(value, str):
            assert value in allowed or re.fullmatch(r"[ast]-1(0[1-9]|1[0-2])", value)
        else:
            assert type(value) is int and value in range(3)

    assert {p.name for p in HERE.rglob("*.json")} == {
        "twelve.json", "states.json", "schema.json", "sample.json",
    }
    for name in ("twelve.json", "states.json"):
        data = load(HERE / name)
        report(data)  # closed field set
        check(data)
