"""Test fair comparisons, reduction order and replay from untrusted data."""
from hashlib import sha256
from itertools import product

import pytest

from winnilab import bundle
from winnilab_studio.cli import main
from winnilab_studio.experiment import (
    AXES, LIMIT, POLICIES, case, compare, full_grid, replay, search, sweep,
)


@pytest.fixture(scope="module")
def report():
    return sweep(**full_grid())


def test_complete_comparison_has_same_workload_and_stable_order(report):
    assert report == sweep(**{k: list(reversed(opts)) for k, opts in AXES.items()})
    assert not report["witnesses"]
    assert len(report["runs"]) == 384
    assert len({r["digest"] for r in report["runs"]}) == 384
    points = list(product(*AXES.values()))
    for policy in POLICIES:
        subset = [r for r in report["runs"] if r["policy"] == policy]
        assert [(r["service"], r["fault"], r["delay"], r["ttl"]) for r in subset] == points


def test_every_minimum_is_first_in_global_order(report):
    for r in report["runs"]:
        if not r["failure"]:
            assert r["minimum"] is None
            continue
        matches = [other for other in report["runs"]
                   if all(other[k] == r[k] for k in ("service", "fault", "policy", "failure"))]
        best = min((other["delay"], -other["ttl"]) for other in matches)
        assert r["minimum"] == {"delay": best[0], "ttl": -best[1]}


def test_out_of_slice_witnesses_never_inflate_metrics():
    result = sweep(services=["ferry"], faults=["late"], delays=[50], ttls=[100])
    assert len(result["runs"]) == 3
    assert len(result["witnesses"]) == 9
    for ttl in (150, 250, 500):
        assert {r["policy"] for r in result["witnesses"]
                if r["delay"] == 0 and r["ttl"] == ttl} == set(POLICIES)
    probe, reduced = search(result, "reconcile")
    assert probe["delay"] == 50 and probe["ttl"] == 100
    assert reduced == case("ferry", "late", 0, 150, "reconcile")
    assert compare(reduced, ttl=250)["status"] == "pass"
    assert compare(reduced, delay=150)["status"] == "pass"
    assert reduced["status"] == "fail"


def test_subset_is_identical_to_filtering_the_full_snapshot(report):
    for service, fault in product(AXES["services"], AXES["faults"]):
        subset = sweep(services=[service], faults=[fault], delays=[350, 50], ttls=[100, 250])
        assert subset["runs"] == [r for r in report["runs"] if r["service"] == service
                                  and r["fault"] == fault and r["delay"] in (350, 50)
                                  and r["ttl"] in (100, 250)]
        assert all(r in report["runs"] for r in subset["witnesses"])


@pytest.mark.parametrize("bad", [
    {"services": []}, {"services": ["ferry", "ferry"]}, {"faults": ["unsupported"]},
    {"delays": [False]}, {"delays": [0.0]}, {"ttls": [100, None]}, {"faults": "late"},
    {"delays": [350, 50, 150, 0, 50]}, {"policies": ["local"]}, {"output": "file"},
])
def test_reject_invalid_axes(bad):
    with pytest.raises(ValueError):
        sweep(**{**full_grid(), **bad})


def test_cli_export_replay_and_regression_gate(tmp_path):
    output = tmp_path / "regression.json"
    assert main(["find", "-o", str(output)]) == 0
    original = output.read_bytes()
    saved = replay(output)
    assert saved["failure"] == "duplicate" and saved["policy"] == "reconcile"
    assert main(["find", "--policy", "local", "-o", str(output)]) == 2
    assert main(["replay", str(output)]) == 0
    assert main(["check", str(output)]) == 1
    assert main(["check", str(output), "--ttl", "250"]) == 0
    assert output.read_bytes() == original
    empty = tmp_path / "empty.json"
    assert main(["find", "--faults", "none", "-o", str(empty)]) == 1
    assert not empty.exists()
    assert main(["sweep", "--services", "workshop", "--faults", "reply",
                 "--ttls", "100", "--delays", "0", "-o", str(empty)]) == 0
    assert len(bundle.decode(empty.read_bytes())["runs"]) == 3
    assert main(["replay", str(empty)]) == 2


def test_reject_edited_and_resigned_exports(tmp_path):
    output = tmp_path / "bad.json"
    saved = case("ferry", "late", 0, 150, "reconcile")
    saved["events"][0]["detail"] = "changed"
    output.write_bytes(bundle.canonical(saved))
    with pytest.raises(ValueError, match="checksum"):
        replay(output)
    saved.pop("digest")
    saved["digest"] = sha256(bundle.canonical(saved)).hexdigest()
    output.write_bytes(bundle.canonical(saved))
    with pytest.raises(ValueError, match="differs"):
        replay(output)
    for raw in (b'{"ttl":100,"ttl":150}', b"{}" + b" " * LIMIT, b"null", b"\xff"):
        output.write_bytes(raw)
        with pytest.raises(ValueError):
            replay(output)
