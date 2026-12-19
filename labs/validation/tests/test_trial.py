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
    assert "first_fault_seconds" not in summary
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
    assert "first_fault_seconds" not in summary


def test_first_fired_verified_case_stops_clock_even_on_interruption(clock, monkeypatch):
    folder = Path("timed")
    path = config("existing")
    trial.start(folder, "adk")
    clock(90)
    trial.record(folder, path)
    original = trial.faults._execute

    def slow(config_path, directory, cases, attempt):
        for case, evidence in original(config_path, directory, cases, attempt):
            clock(5)
            if case == "lost_reply":
                raise ValueError("Interrupted")
            yield case, evidence

    with monkeypatch.context() as patch:
        patch.setattr(trial.faults, "_execute", slow)
        with pytest.raises(ValueError, match="Interrupted"):
            trial.matrix(folder, path, 1)
    clock(40)
    trial.matrix(folder, path, 1)
    summary = trial.summarize(folder)[-1]
    assert summary["seconds"] == 90
    assert summary["first_fault_seconds"] == 100
    assert summary["cases"][1]["at_ms"] == 10
    assert summary["incomplete_matrices"] == 1
    marker = next(folder.glob("partial-*/first-fault.local.json"))
    replace(marker, seconds=89)
    with pytest.raises(ValueError, match="timing"):
        trial.summarize(folder)
    replace(marker, seconds=100, digest="a" * 64)
    with pytest.raises(ValueError, match="evidence differs"):
        trial.summarize(folder)


def setup_sheet(name, blocks, follow_up=False):
    folder = Path(name)
    note = dict(reproduction="Sanitized example of a dependency conflict", reference="#123")
    trial.write(folder / "setup.local.json",
                dict(application="secret-app-" + name.split("-")[0], revision="private-revision",
                     sdk="private-sdk-version", environment="secret-env-" + name,
                     blocks=blocks, follow_up=note if follow_up else None))


def test_private_setup_review_keeps_retests_and_omits_provenance(clock, capsys):
    from labs.validation import setup_review
    app = config("adk_client")
    adk = Path("adk")
    trial.start(adk, "adk", True)
    clock(901)
    trial.record(adk, None, help_seconds=10, adapter=2, production=1)
    setup_sheet("adk", ["install"], True)

    other = Path("openai")
    trial.start(other, "openai", True)
    clock(40)
    trial.record(other, None, help_seconds=5)
    setup_sheet("openai", ["unsupported"], True)

    retest = Path("adk-2")
    trial.start(retest, "adk", True)
    clock(10)
    trial.record(retest, None)
    clock(890)
    trial.record(retest, app)
    clock(60)
    trial.matrix(retest, app, 1)
    setup_sheet("adk-2", ["configure"])
    preview = setup_review.review(Path.cwd())
    assert preview["status"] == "pending review"
    assert (preview["denominator"], preview["met"], preview["attempts"]) == (3, 1, 4)
    assert preview["runs"][0] == dict(framework="adk", retest=False, outcome="missed",
                                     verdict_seconds=None, first_fault_seconds=None, fault_status="blocked",
                                     elapsed=901, attempts=1, blocked=["install"],
                                     help=10, adapter=2, production=1)
    assert preview["runs"][1]["retest"]
    assert preview["runs"][1]["verdict_seconds"] == 900
    assert preview["runs"][1]["first_fault_seconds"] == 960
    assert preview["runs"][1]["fault_status"] == "observed"
    assert preview["runs"][2]["outcome"] == "inconclusive"
    decisions = dict(adk="missed", openai="inconclusive")
    approval = dict(review_digest=preview["review_digest"], independent=True, existing_non_sample_apps=True,
                    clean_environments=True, timing_and_diffs=True, follow_ups_checked=True,
                    consent=True, decisions=decisions)
    trial.write(Path("approved.local.json"), approval)
    assert setup_review.main([".", "--approval", "approved.local.json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "reviewed" and report["decisions"] == decisions
    for hidden in ("secret", "private", "Sanitized", "#123", "digest", "confidential", "adk_client",
                   "proposed", "published", "score"):
        assert hidden not in json.dumps(report)
    for bad in (dict(consent=False), dict(existing_non_sample_apps=False),
                dict(decisions=dict(decisions, adk="met"))):
        with pytest.raises(ValueError, match="Review"):
            setup_review.review(Path.cwd(), dict(approval, **bad))
    replace(adk / "setup.local.json", revision="another")
    with pytest.raises(ValueError, match="stale"):
        setup_review.review(Path.cwd(), approval)
    replace(adk / "setup.local.json", follow_up=None)
    with pytest.raises(ValueError, match="reproduction"):
        setup_review.review(Path.cwd())
    adk.rename("removed")
    (Path("removed") / "start.local.json").rename("saved.local.json")
    with pytest.raises(ValueError, match="original"):
        setup_review.review(Path.cwd())


def test_private_setup_requires_independent_pair_and_complete_records(clock):
    from labs.validation import setup_review
    for sdk in ("adk", "other"):
        trial.start(Path(sdk), sdk, True)
        clock(30)
        trial.record(Path(sdk), config(sdk + "_client"))
        setup_sheet(sdk, [])
    sheet = Path("other/setup.local.json")
    preview = setup_review.review(Path.cwd())
    assert preview["met"] == 2
    assert all(row["fault_status"] == "not_run" for row in preview["runs"])
    with pytest.raises(ValueError, match="Attempt the fault matrix"):
        setup_review.review(Path.cwd(), {})
    trial.matrix(Path("adk"), Path("adk_client.json"), 2)
    row = setup_review.review(Path.cwd())["runs"][0]
    assert row["fault_status"] == "untriggered" and row["first_fault_seconds"] is None
    for changes, message in [(dict(environment="secret-env-adk"), "separate"),
                             (dict(application="secret-app-adk"), "distinct"),
                             (dict(blocks=["install"]), "blocked"),
                             (dict(sdk=""), "provenance")]:
        original = sheet.read_bytes()
        replace(sheet, **changes)
        with pytest.raises(ValueError, match=message):
            setup_review.review(Path.cwd())
        sheet.write_bytes(original)
    replace(Path("adk/start.local.json"), practice=True)
    with pytest.raises(ValueError, match="Practice"):
        setup_review.review(Path.cwd())


def test_setup_review_does_not_print_private_parse_errors(tmp_path, monkeypatch, capsys):
    from labs.validation import setup_review

    def fail(*_):
        raise ValueError("Unexpected private-app-name in /private/path")

    monkeypatch.setattr(setup_review, "review", fail)
    assert setup_review.main([str(tmp_path)]) == 2
    captured = capsys.readouterr()
    assert not captured.out and "private" not in captured.err and "Review stopped" in captured.err
