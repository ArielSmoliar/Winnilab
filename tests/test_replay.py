from pathlib import Path

import pytest

from winnilab import booking, bundle, cli

EXAMPLE = Path(__file__).parents[1] / "examples/booking/scenario.json"


@pytest.mark.parametrize("policy, fault, rate, code", [
    ("local", "after", 19800, 1), ("shared", "after", 19800, 0), ("local", "before", 24000, 2),
])
def test_outcomes_replay_and_no_overwrite(tmp_path, capsys, policy, fault, rate, code):
    source, output = tmp_path / "scenario", tmp_path / "run"
    scenario = bundle.load_scenario(EXAMPLE)
    scenario.update(policy=policy, fault=fault)
    scenario["rates_cents"][-1] = rate
    source.write_bytes(bundle.canonical(scenario))
    args = ["run", str(source), "-o", str(output)]
    assert cli.main(args) == code
    original = output.read_bytes()
    run = bundle.load_bundle(output)
    assert cli.main(["replay", str(output)]) == 0
    assert f"match: {run['checks']['status']}" in capsys.readouterr().out
    assert cli.main(args + ["--label", "different"]) == 2
    assert "already exists" in capsys.readouterr().err
    assert output.read_bytes() == original
    assert set(tmp_path.iterdir()) == {source, output}


def test_replay_first_mismatch_after_valid_rehash(tmp_path, capsys):
    saved = booking.run(bundle.load_scenario(EXAMPLE))
    saved["events"][4]["output"]["key"] = "sensitive"
    saved["events"][4]["changes"]["watch_key"] = "sensitive"
    saved["events"][13]["input"]["key"] = "sensitive"
    saved["behavior_digest"] = bundle.behavior_digest(saved)
    saved["integrity_digest"] = bundle.integrity_digest(saved)
    path = tmp_path / "changed"
    path.write_bytes(bundle.canonical(saved))
    assert cli.main(["replay", str(path)]) == 2
    error = capsys.readouterr().err
    assert "event 5.output.key" in error
    assert "sensitive" not in error


def test_invalid_inputs_block_execution(monkeypatch, tmp_path):
    def blocked(*args, **kwargs):
        pytest.fail("execution reached")

    monkeypatch.setattr(booking, "run", blocked)
    for fixture in ["tampered", "incompatible", "malformed"]:
        assert cli.main(["replay", str(Path(__file__).parent / "fixtures" / f"{fixture}.json")]) == 2
    assert cli.main(["run", str(tmp_path / "missing"), "-o", str(tmp_path / "output")]) == 2
    assert not (tmp_path / "output").exists()


def test_failed_publish_cleans_temp_file(monkeypatch, tmp_path):
    def fail(*args):
        raise PermissionError("denied")

    monkeypatch.setattr(cli.os, "link", fail)
    assert cli.main(["run", str(EXAMPLE), "-o", str(tmp_path / "result")]) == 2
    assert not list(tmp_path.iterdir())


def test_replay_ignores_provenance(tmp_path):
    saved = booking.run(bundle.load_scenario(EXAMPLE))
    saved["events"][4]["provenance"] = "inherited"
    saved["integrity_digest"] = bundle.integrity_digest(saved)
    path = tmp_path / "inherited"
    path.write_bytes(bundle.canonical(saved))
    assert cli.replay(path)["behavior_digest"] == saved["behavior_digest"]
