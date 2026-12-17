from pathlib import Path

import pytest

from winnilab import bundle as b

FIX = Path(__file__).parent / "fixtures"


def sample():
    return b.load_bundle(FIX / "valid.json", execute=True)


@pytest.mark.parametrize("name, error", [("malformed", "parents"), ("tampered", "integrity")])
def test_reject(name, error):
    with pytest.raises(b.ContractError, match=error):
        b.load_bundle(FIX / f"{name}.json")


def test_compatibility():
    path = FIX / "incompatible.json"
    assert not b.compatible(b.load_bundle(path))
    with pytest.raises(b.ContractError, match="inspect only"):
        b.load_bundle(path, execute=True)


@pytest.mark.parametrize("raw", [
    b"", b"{", b'{"a":1,"a":2}', b"1.25", b"Infinity", b"NaN", b"\xff",
    b"[" * 34 + b"]" * 34, b"9007199254740992", br'"\ud800"', b" " * (b.MAX_BYTES+1)
])
def test_bad_data(raw):
    with pytest.raises(b.ContractError):
        b.decode(raw)


def test_digest_projection():
    x = sample()
    x["label"] = "another run"
    x["events"][0]["provenance"] = "inherited"
    assert b.behavior_digest(x) == x["behavior_digest"]
    assert b.integrity_digest(x) != x["integrity_digest"]
    x["events"][0]["output"]["key"] = "unexpected"
    assert b.behavior_digest(x) != x["behavior_digest"]
    x["integrity_digest"] = b.integrity_digest(x)
    with pytest.raises(b.ContractError, match="behavior"):
        b.validate_bundle(x)


@pytest.mark.parametrize("changes", [
    {"id": True}, {"seq": 0}, {"at_ms": -1}, {"at_ms": 0}, {"parents": [1, 1]},
    {"logical_id": "trip-482/request"}, {"changes": {"rooms": [None]}},
    {"intent_id": "bad"}, {"attempt": False}, {"changes": {"fault_fired": 1}},
])
def test_structural_rules(changes):
    x = sample()
    x["events"][1].update(changes)
    x["behavior_digest"] = b.behavior_digest(x)
    x["integrity_digest"] = b.integrity_digest(x)
    with pytest.raises(b.ContractError):
        b.validate_bundle(x)


@pytest.mark.parametrize("patch", [{"version": 2}, {"checkpoint": {}}, {"events": []},
                                   {"lineage": {}}, {"recordings": [1]}, {"extra": 1}])
def test_reject_unsupported_bundle(patch):
    with pytest.raises(b.ContractError):
        b.validate_bundle(sample() | patch)


@pytest.mark.parametrize("patch", [{"version": True}, {"policy": "other"}, {"fault": None},
                                   {"rates_cents": []}, {"rates_cents": [True]}, {"outcome": "pass"}])
def test_bad_input(patch):
    with pytest.raises(b.ContractError):
        b.validate_scenario(sample()["scenario"] | patch)


def test_size_boundary_and_path(tmp_path):
    x = sample()
    x["events"][0]["input"]["extra"] = ""
    x["events"][0]["input"]["extra"] = "x" * (b.MAX_BYTES - len(b.canonical(x)))
    x["behavior_digest"] = b.behavior_digest(x)
    x["integrity_digest"] = b.integrity_digest(x)
    raw = b.canonical(b.validate_bundle(x))
    assert len(raw) == b.MAX_BYTES
    path = tmp_path / "bundle"
    with pytest.raises(b.ContractError, match="Cannot read"):
        b.load_bundle(path)
    path.write_bytes(raw + b" ")
    with pytest.raises(b.ContractError, match="MiB"):
        b.load_bundle(path)
