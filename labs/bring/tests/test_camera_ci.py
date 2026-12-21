"""Use trusted local code for verdicts and treat every supplied file as data."""
import json
from pathlib import Path
import shutil
import sys

import pytest

from bring import camera_ci, shopping
from winnilab import bundle

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def project(tmp_path, monkeypatch):
    shutil.copy(ROOT / "examples/shopper.py", tmp_path)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def run(*args):
    return camera_ci.main(list(args))


def export(agent="shopper:retry"):
    report = shopping.run(agent)
    Path("bad.json").write_bytes(bundle.canonical(report))
    assert run("export", "bad.json", "--out", "case.json") == 0
    return Path("case.json")


def check(agent="shopper:verify"):
    return run("check", agent, "--case", "case.json")


def test_doctor_does_not_run(project, capsys):
    Path("agent.py").write_text('print("personal note")\ndef decide(**kwargs): raise AssertionError')
    assert run("doctor", "agent:decide") == 0
    assert "personal note" not in capsys.readouterr().out
    assert check() == 2
    err = capsys.readouterr().err
    assert "winnilab-camera export" in err
    assert "Retry with winnilab-camera check" in err


@pytest.mark.parametrize("name,expected", [
    ("bad", "module:function"), ("not_here:run", "cp -n"),
    ("wrong:run", "checkout"), ("wrong:missing", "module:function")
])
def test_setup_errors(project, name, expected, capsys):
    Path("wrong.py").write_text("def run(user): pass")
    assert run("doctor", name) == 2
    assert expected in capsys.readouterr().err


def test_environment(project, monkeypatch, capsys):
    with monkeypatch.context() as patch:
        patch.setattr(sys, "version_info", (3, 12))
        assert run("doctor", "shopper:retry") == 2
        assert "python3.13 -m venv" in capsys.readouterr().err
    monkeypatch.setattr(camera_ci, "find_spec", lambda name: name != "google.adk")
    assert run("doctor", "shopper:verify", "--extra", "adk") == 2
    assert "bring[adk]" in capsys.readouterr().err
    monkeypatch.setattr(camera_ci, "find_spec", lambda name: False)
    assert run("doctor", "shopper:verify") == 2
    assert "pip install" in capsys.readouterr().err


def test_evidence_is_only_data(project):
    case = export()
    original = case.read_bytes()
    assert run("export", "bad.json", "--out", "case.json") == 2
    assert case.read_bytes() == original
    assert all(part not in original for part in (b"shopper", b"retry.json", bytes(project)))
    Path("unsafe.py").write_text("open('unexpected','w').close()")
    for changes in [{"agent": "unsafe:run"}, {"expected": {}}, {"scenario_version": 0},
                    {"failure": "PASS"}, {"checkpoint": None}]:
        case.write_text(json.dumps(dict(json.loads(original), **changes)))
        assert check("unsafe:run") == 2
        assert not Path("unexpected").exists()
    tampered = dict(json.loads(Path("bad.json").read_bytes()), verdict="pass")
    Path("bad.json").write_text(json.dumps(tampered))
    assert run("export", "bad.json", "--out", "tampered.json") == 2
    assert not Path("tampered.json").exists()


@pytest.mark.parametrize("body", ["raise SystemExit(0)", "raise ValueError('private note')",
                                  "def run(**kw): raise SystemExit(0)",
                                  "def run(**kw): raise ImportError('private note')"])
def test_callback_cannot_fake_success(project, body, capsys):
    export()
    Path("broken.py").write_text(body)
    assert check("broken:run") == 2
    out = capsys.readouterr()
    assert "private note" not in out.err + out.out


def test_edit_and_revert_without_changing_fixture(project):
    case = export()
    original = case.read_bytes()
    source = Path("local.py")
    for name, expected in [("retry", 1), ("verify", 0), ("retry", 1)]:
        source.write_text(Path("shopper.py").read_text() + "\nrun = " + name)
        assert check("local:run") == expected
        assert case.read_bytes() == original
    source.write_text("def run(**kwargs): return None")
    assert check("local:run") == 3
    # A repair that drops all orders when the first reply is prompt fails the normal control.
    source.write_text(Path("shopper.py").read_text().replace("return reply",
                        "return reply if reply.get('recovered') else None").replace(
                        "            reply = find_order(order)",
                        "            return find_order(order)"))
    assert shopping.run("local:verify")["verdict"] == "pass"
    assert check("local:verify") == 1


def test_preflight_reads_do_not_shift_checkpoint(project):
    source = Path("shopper.py").read_text()
    Path("local.py").write_text(source.replace("    reply = checkout(order, item, qty)\n    if",
                         "    find_order(order)\n    reply = checkout(order, item, qty)\n    if"))
    export("local:retry")
    assert check("local:verify") == 0
    assert check("local:retry") == 1
