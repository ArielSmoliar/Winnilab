from pathlib import Path

import pytest
from regression import replay
from winnilab import bundle

from evidence_lab import build, extract, read, verify
from evidence_lab.cli import main

SAMPLES = Path(__file__).resolve().parents[1] / "examples"
PAIR = [str(SAMPLES / name) for name in ("caller.json", "ledger.json")]


@pytest.fixture
def saved():
    return build(*map(read, PAIR), {"ttl_ms": 150, "deadline_ms": 400})


def test_round_trip_and_cli(tmp_path, capsys):
    file = str(tmp_path / "test.json")
    output = str(tmp_path / "run.json")
    assert main(["analyze", *PAIR, "-o", file]) == 0
    assert main(["verify", file]) == 0
    assert "first failure at 560 ms" in capsys.readouterr().out
    before = Path(file).read_bytes()
    assert main(["check", file]) == 1
    assert main(["check", file, "--deadline-ms", "430"]) == 1
    assert main(["check", file, "--deadline-ms", "431"]) == 0
    assert main(["check", file, "--ttl-ms", "181"]) == 0
    assert main(["check", file, "--handler", "shared", "--ttl-ms", "181"]) == 1
    assert main(["extract", file, "-o", output]) == 0
    assert main(["extract", file, "--at-ms", "559", "-o", output]) == 2
    assert replay(read(output))["status"] == "fail"
    assert read(output)["case"]["arrival_ms"] == 560
    assert main(["analyze", *PAIR, "--ttl-ms", "200", "-o", file]) == 2
    assert Path(file).read_bytes() == before


def test_adaptive_deadline(tmp_path):
    caller, ledger = map(read, PAIR)
    caller.update(timeout_ms=450, returned_ms=460)
    ledger["retry"]["at_ms"] = 460
    pair = []
    for role, data in [("caller", caller), ("ledger", ledger)]:
        path = tmp_path / role
        path.write_bytes(bundle.canonical(data))
        pair.append(str(path))
    output = str(tmp_path / "saved")
    assert main(["analyze", *pair, "--deadline-ms", "400"]) == 2
    assert main(["analyze", *pair, "-o", output]) == 0
    assert verify(read(output))["settings"]["deadline_ms"] == 451


def test_no_passing_empty_set(tmp_path, saved, capsys):
    ledger = saved["ledger"]
    ledger["id"] = "other"
    path = tmp_path / "conflict"
    path.write_bytes(bundle.canonical(ledger))
    file = str(tmp_path / "saved")
    assert main(["analyze", PAIR[0], str(path), "-o", file]) == 2
    assert main(["verify", file]) == main(["check", file]) == 2
    assert "ledger.id" in capsys.readouterr().out
    assert not verify(read(file))["report"]["strategies"]
    with pytest.raises(ValueError, match="No compatible"):
        extract(read(file), "reconcile")


def test_exact_replays_only(saved):
    assert replay(extract(saved, "reconcile", 559))["status"] == "pass"
    assert replay(extract(saved, "shared"))["status"] == "fail"
    for handler, arrival in [("other", 370), ("original", 349), ("original", True)]:
        with pytest.raises(ValueError):
            extract(saved, handler, arrival)
    protected = build(saved["caller"], saved["ledger"], dict(saved["settings"], ttl_ms=181))
    with pytest.raises(ValueError, match="No failure"):
        extract(protected, "reconcile")
    assert replay(extract(protected, "reconcile", 590))["status"] == "pass"


@pytest.mark.parametrize("bad", [None, False, {}, {"version": True}, {"surplus": 3}, {"report": []}])
def test_schema(saved, bad):
    with pytest.raises(ValueError):
        verify({**saved, **bad} if bad else bad)


def test_stale_report(tmp_path, saved):
    saved["report"]["strategies"]["reconcile"]["failure_ranges"][0][0] += 1
    with pytest.raises(ValueError, match=r"handoff.report.strategies.reconcile.failure_ranges\[0\]\[0\]"):
        verify(saved)
    path = tmp_path / "old"
    path.write_bytes(bundle.canonical(saved))
    assert main(["check", str(path), "--ttl-ms", "999"]) == 2
    assert main(["extract", str(path), "-o", str(tmp_path / "run")]) == 2
    assert not (tmp_path / "run").exists()


@pytest.mark.parametrize("raw", [b'{"x":1,"x":2}', b'1e1', b'1.0', b'\xff', b' ' * 65537, b'[' * 2000])
def test_invalid_file(tmp_path, raw):
    path = tmp_path / "invalid"
    path.write_bytes(raw)
    with pytest.raises(ValueError):
        read(path)
    assert main(["verify", str(path)]) == 2
