"""Synthetic local files exercise the private review protocol without awarding points."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from labs.validation import trial

ROOT = trial.ROOT
FIXTURES = ROOT / "docs/demos"
APP = '''
from urllib.request import Request, urlopen
import json
def run(url):
    def invoke(operation):
        body=json.dumps(dict(trip="private-destination", seats=1, key="confidential")).encode()
        req=Request(url+"/"+operation, data=body, headers={"Content-Type":"application/json"})
        with urlopen(req, timeout=5) as res:
            return json.load(res)
    first = invoke("reserve")
    found = invoke("lookup")
    return first if first==found else invoke("reserve")
'''


def replace(path, **values):
    path.write_text(json.dumps(dict(trial.read(path), **values)))


@pytest.fixture
def clock(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    now = [1_000_000_000_000]
    monkeypatch.setattr(trial.time, "time_ns", lambda: now[0])
    def advance(seconds):
        now[0] += seconds * 1_000_000_000
    return advance


def config(name):
    Path(f"{name}.py").write_text(APP)
    cfg = trial.read(ROOT / "labs/bring/connect.json")
    cfg.update(agent=name + ":run", kwargs={})
    cfg["expected"].update(key="confidential", trip="private-destination")
    path = Path(name + ".json")
    trial.write(path, cfg)
    return path


def approval(report):
    return dict(review_digest=report["review_digest"], independent=True, consent=True,
                existing_apps=True, timing_and_diffs=True, evidence_checked=True)


def checks():
    return dict(worlds=trial.read(FIXTURES / "m22.json")["worlds"],
                regression=trial.read(FIXTURES / "m21.json")["digest"])


def test_review_binds_attempts_and_controls(clock):
    a, b = Path("one"), Path("two")
    for folder, sdk in [(a, "adk"), (b, "openai")]:
        trial.start(folder, sdk, True)
        path = config(sdk + "_client")
        clock(10)
        trial.record(folder, None, help_seconds=5)
        clock(890)
        assert trial.record(folder, path)["elapsed"] == 900
        with pytest.raises(ValueError, match="already"):
            trial.record(folder, path)
        if sdk == "adk":
            trial.matrix(folder, path, 1)
    control = checks()
    before = trial.report([a,b], control)
    assert before["status"] == "pending review" and "proposed" not in before
    assert before["published"] == 14
    review = approval(before)
    after = trial.report([b,a], control, review)
    assert after["proposed"] == 18 and after["published"] == 14
    assert after["trials"][0]["blocked"] == 1 and after["trials"][0]["help"] == 5
    assert all(s not in json.dumps(after) for s in ("digest","confidential","private-destination","adk_client"))
    for field in review.keys() - {"review_digest"}:
        with pytest.raises(ValueError, match="review"):
            trial.report([a,b], control, {**review, field: False})
    with pytest.raises(ValueError):
        trial.report([a,b], dict(control, regression="0"*64), review)
    with pytest.raises(ValueError):
        trial.report([a,b], None, review)
    replace(b / "try-0001/attempt.local.json", adapter=2)
    with pytest.raises(ValueError, match="stale"):
        trial.report([a,b], control, review)
    revised = trial.report([a,b], control)
    assert not revised["reproduced"]["integration"]
    assert trial.report([a,b], control, approval(revised))["proposed"] == 16
    replace(a / "matrix/lost_reply.local.json", ledger=[])
    with pytest.raises(ValueError):
        trial.report([a,b], control)


def test_install_free_start_and_blocked_report(tmp_path):
    cmd = [sys.executable, "-S", trial.__file__]
    subprocess.run(cmd + ["start", tmp_path / "run", "--framework", "adk"], check=True)
    subprocess.run(cmd + ["record", tmp_path / "run", "--blocked"], check=True)
    report = trial.report([tmp_path / "run"])
    assert report["trials"][0]["blocked"] == 1
    assert report["trials"][0]["seconds"] is None
    with pytest.raises(ValueError, match="Practice"):
        trial.report([tmp_path / "run"], approval=approval(report))


def test_keep_errors_late_attempts_and_unfired_faults(clock):
    folder = Path("timed")
    trial.start(folder, "adk")
    with pytest.raises(FileExistsError):
        trial.start(folder, "adk")
    clock(20)
    with pytest.raises(FileNotFoundError):
        trial.record(folder, Path("missing"), help_seconds=10)
    clock(881)
    path = config("agent")
    trial.record(folder, path)
    trial.matrix(folder, path, 2)
    summary = trial.report([folder])["trials"][0]
    assert summary["seconds"] == 901 and summary["blocked"] == 1
    assert not summary["setup"] and not summary["fault_coverage"]
    with pytest.raises(ValueError):
        trial.matrix(folder, path, 1)


def test_no_reused_trials_or_substituted_config(clock):
    path = config("app")
    a, b = Path("a"), Path("b")
    trial.start(a, "adk", True)
    clock(5)
    trial.record(a, path)
    shutil.copytree(a,b)
    replace(b / "start.local.json", framework="other", started_ns=trial.time.time_ns())
    with pytest.raises(ValueError):
        trial.report([a,b])
    replace(path, agent="different:run")
    with pytest.raises(ValueError, match="same reviewed"):
        trial.matrix(a, path, 1)


def test_practice_agents_and_partial_failures(clock, monkeypatch):
    folder = Path("trial")
    trial.start(folder, "adk", True)
    with pytest.raises(ValueError, match="practice only"):
        trial.record(folder, ROOT / "labs/bring/connect.json")
    path = config("existing")
    clock(20)
    trial.record(folder, path, production=1)
    def interrupt(*args):
        raise ValueError("Interrupted")
    monkeypatch.setattr(trial.faults, "collect", interrupt)
    with pytest.raises(ValueError, match="Interrupted"):
        trial.matrix(folder, path, 1)
    summary = trial.summarize(folder)[-1]
    assert summary["incomplete_matrices"] == 1
    assert not summary["setup"] and not summary["fault_coverage"]
