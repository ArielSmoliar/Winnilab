"""Cross-mode comparisons, exported history integrity and CLI controls."""
from copy import deepcopy
from hashlib import sha256
import socket

import pytest

from winnilab import bundle
from winnilab_worlds import experiment
from winnilab_worlds.cli import main
from winnilab_worlds.experiment import DEFAULT, LIMIT, month, replay, settings


def test_all_comparisons_and_signal_loss(monkeypatch):
    def forbid(*args, **kwargs):
        pytest.fail("External network access attempted")

    monkeypatch.setattr(socket.socket, "connect", forbid)
    monkeypatch.setattr(socket, "getaddrinfo", forbid)
    digests = set()
    for config in settings():
        report = month(**config)
        assert len(bundle.canonical(report)) <= LIMIT
        digests.add(report["digest"])
        runs = report["runs"]
        assert runs["detailed"]["differences"] == []
        day = config["revoke"]
        lost = config["signal"] == "lost"
        assert runs["mixed"]["differences"] == ([day] if lost else [])
        assert {day, day + 4}.issubset(runs["snapshot"]["differences"])
        for mode in runs.values():
            assert mode["differences"] == [
                x["day"] for x, y in zip(mode["days"], runs["detailed"]["days"], strict=True)
                if x["decision"] != y["decision"]
            ]
    assert len(digests) == 72


def test_guard_changes_only_commit_and_downstream_effects():
    baseline = month(**dict(DEFAULT, signal="lost"))
    changed = month(**dict(DEFAULT, signal="lost", guard="verify"))
    for name, run in baseline["runs"].items():
        other = changed["runs"][name]
        assert run["differences"] == other["differences"]
        assert [x["decision"] for x in run["days"]] == [x["decision"] for x in other["days"]]
        delta = run["summary"]["spent"] - other["summary"]["spent"]
        assert delta == (0 if name == "detailed" else 12)
    assert baseline["runs"]["mixed"]["days"][14]["violation"]
    assert changed["runs"]["mixed"]["days"][14]["effect"] == "blocked"
    assert changed["runs"]["snapshot"]["summary"]["conflicts"] == 4


def test_refuse_mismatched_workload(monkeypatch):
    real = experiment.simulate

    def altered(**config):
        run = real(**config)
        if config["mode"] == "mixed":
            run["days"][3]["price"] += 1
        return run

    monkeypatch.setattr(experiment, "simulate", altered)
    with pytest.raises(ValueError, match="external workload"):
        month(**DEFAULT)


@pytest.mark.parametrize("invalid", [
    {"person": "someone"}, {"cap": 30.0}, {"revoke": False}, {"guard": ["token"]},
    {"signal": "offline"}, {"path": "ignored"}, {"mode": "detailed"},
])
def test_only_known_configs(invalid):
    with pytest.raises(ValueError):
        month(**{**DEFAULT, **invalid})


def test_check_and_replay_have_different_meanings(tmp_path, capsys):
    path = tmp_path / "month.json"
    assert main(["run", "--signal", "lost", "-o", str(path)]) == 0
    raw = path.read_bytes()
    assert main(["replay", str(path), "--day", "15"]) == 0
    assert "alert.lost" in capsys.readouterr().out
    assert main(["check", str(path), "--mode", "mixed"]) == 1
    assert main(["check", str(path), "--mode", "mixed", "--guard", "verify"]) == 0
    assert main(["check", str(path), "--mode", "detailed"]) == 0
    assert main(["run", "-o", str(path)]) == 2
    assert raw == path.read_bytes()


def test_edited_resigned_corrupt_and_oversize_months(tmp_path):
    path = tmp_path / "month.json"
    original = month(**DEFAULT)
    path.write_bytes(bundle.canonical(original))
    assert replay(path) == original
    modified = deepcopy(original)
    modified["runs"]["snapshot"]["days"][14]["violation"] = False
    path.write_bytes(bundle.canonical(modified))
    with pytest.raises(ValueError, match="checksum"):
        replay(path)
    modified.pop("digest")
    modified["digest"] = sha256(bundle.canonical(modified)).hexdigest()
    path.write_bytes(bundle.canonical(modified))
    with pytest.raises(ValueError, match="differs"):
        replay(path)
    for raw in (b'{"a":0,"a":1}', b'[]', b'null', b'\xff', bundle.canonical(original).ljust(LIMIT + 1)):
        path.write_bytes(raw)
        assert main(["replay", str(path)]) == 2
