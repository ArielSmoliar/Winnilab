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
    assert after["proposed"] is None and after["published"] == 14
    assert "score_review.py" in after["next_step"]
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
    assert trial.report([a,b], control, approval(revised))["proposed"] is None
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


def paired_study(clock, *, trigger=1, late=False):
    from labs.validation import setup_review

    for sdk in ("adk", "openai"):
        folder = Path(sdk)
        path = config(sdk + "_client")
        trial.start(folder, sdk, True)
        clock(901 if late and sdk == "adk" else 50)
        trial.record(folder, path, help_seconds=7)
        clock(11)
        trial.matrix(folder, path, trigger if sdk == "adk" else 2)
        setup_sheet(sdk, [], late and sdk == "adk")
    preview = setup_review.review(Path.cwd())
    return dict(review_digest=preview["review_digest"], independent=True, existing_non_sample_apps=True,
                clean_environments=True, timing_and_diffs=True, follow_ups_checked=True, consent=True,
                decisions=dict(adk="missed" if late else "met", openai="met"))


def score_decisions(report):
    return dict(review_digest=report["review_digest"], independent=True,
                clean_ci_verified=True, ledger_and_receipts_checked=True, consent_to_aggregate=True,
                decisions=dict(integration="advance", faults="advance", business_outcomes="retain",
                               worlds="advance", replay="retain", ci="retain"))


def test_score_review_requires_direct_decisions_and_compares_originals(clock, capsys):
    from labs.validation import score_review

    setup = paired_study(clock)
    study = Path.cwd()
    inputs = (study, setup, checks(), checks())
    pending = score_review.review(*inputs)
    assert pending["status"] == "pending review" and "proposed" not in pending
    assert pending["counts"]["applications"] == pending["counts"]["complete_matrices"] == 2
    assert pending["counts"]["help_seconds"] == 14
    assert pending["counts"]["covered_applications"] == 1
    first, second = pending["applications"]
    assert first["triggered"] == 4 and first["outcomes"]["lost_reply"] == "fail"
    assert second["triggered"] == 0 and second["outcomes"]["lost_reply"] == "inconclusive"
    decision = score_decisions(pending)
    after = score_review.review(*inputs, decision)
    assert after["published"] == 14 and after["proposed"] == 18
    assert after["after"] == dict.fromkeys(score_review.BEFORE, 3)
    for hidden in ("review_digest", "secret", "private", "adk_client", "confidential", "private-destination"):
        assert hidden not in json.dumps(after)

    for field in ("independent", "clean_ci_verified", "ledger_and_receipts_checked", "consent_to_aggregate"):
        for invalid in (False, 1):
            with pytest.raises(ValueError):
                score_review.review(*inputs, dict(decision, **{field: invalid}))
    for dimension in decision["decisions"]:
        missing = decision["decisions"].copy()
        del missing[dimension]
        with pytest.raises(ValueError):
            score_review.review(*inputs, dict(decision, decisions=missing))
        missing[dimension] = "unconfirmed"
        partial = score_review.review(*inputs, dict(decision, decisions=missing))
        assert partial["proposed"] is None and partial["after"][dimension] is None
        assert partial["status"] == "incomplete"
    with pytest.raises(ValueError):
        score_review.review(*inputs, dict(decision, decisions=dict(decision["decisions"], ci="advance")))
    trial.write(Path("setup.json"), setup)
    trial.write(Path("decision.json"), decision)
    trial.write(Path("local.json"), checks())
    trial.write(Path("ci.json"), checks())
    flags = [".", "--setup-approval", "setup.json", "--approval", "decision.json", "--local-controls",
             "local.json", "--ci-controls"]
    assert score_review.main(flags + ["ci.json"]) == 0
    assert json.loads(capsys.readouterr().out) == after
    for path in ("local.json", "customer-secret-path"):
        assert score_review.main(flags + [path]) == 2
        out = capsys.readouterr()
        assert not out.out and "secret" not in out.err
    replace(Path("adk/setup.local.json"), revision="substituted")
    with pytest.raises(ValueError, match="stale"):
        score_review.review(*inputs, decision)


def test_score_review_refuses_missing_or_changed_clean_ci(clock):
    from labs.validation import score_review

    study = Path.cwd()
    setup = paired_study(clock)
    original = score_review.review(study, setup, checks(), checks())
    approved = score_decisions(original)
    for field in ("population_digest", "ninety_days", "after_day_8", "fresh", "channels", "ci",
                  "extra-private-field", "regression", "missing"):
        ci = checks()
        if field == "missing":
            ci = None
        elif field == "regression":
            ci[field] = "0"*64
        else:
            ci["worlds"][field] = "sensitive-mismatch"
        saved = trial.canonical(ci)
        pending = score_review.review(study, setup, checks(), ci)
        assert not pending["reproduced"]["worlds"] and pending["controls"]["mismatches"]["ci"]
        assert "sensitive" not in json.dumps(pending) and "private-field" not in json.dumps(pending)
        assert "proposed" not in pending
        for decision in (approved, score_decisions(pending)):
            with pytest.raises(ValueError):
                score_review.review(study, setup, checks(), ci, decision)
        assert saved == trial.canonical(ci)


def test_misses_and_retests_cannot_earn_missing_points(clock):
    from labs.validation import score_review, setup_review
    setup = paired_study(clock, trigger=2, late=True)
    study = Path.cwd()
    original = score_review.review(study, setup, checks(), checks())
    retest = Path("adk-2")
    path = config("retest_client")
    trial.start(retest, "adk", True)
    clock(10)
    trial.record(retest, path)
    clock(20)
    trial.matrix(retest, path, 1)
    setup_sheet("adk-2", [])
    with pytest.raises(ValueError, match="stale"):
        score_review.review(study, setup, checks(), checks())
    setup["review_digest"] = setup_review.review(study)["review_digest"]
    inputs = (study, setup, checks(), checks())
    preview = score_review.review(*inputs)
    assert preview["counts"]["retests"] == 1 and preview["counts"]["runs"] == 3
    assert preview["applications"] == original["applications"]
    assert preview["counts"]["covered_applications"] == 0
    assert not preview["reproduced"]["integration"] and not preview["reproduced"]["faults"]
    decision = score_decisions(preview)
    with pytest.raises(ValueError, match="increase"):
        score_review.review(*inputs, decision)
    decision["decisions"]["integration"] = "retain"
    with pytest.raises(ValueError, match="increase"):
        score_review.review(*inputs, decision)
    decision["decisions"]["faults"] = "retain"
    result = score_review.review(*inputs, decision)
    assert result["proposed"] == 15 and result["after"]["integration"] == 1
    assert result["after"]["faults"] == 2
