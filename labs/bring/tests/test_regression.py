"""Report integrity is distinct from whether the policy satisfies its checks."""
import asyncio
import json

import pytest

from bring import regression as lab


def test_clean_report_reopens_and_cannot_be_overwritten(tmp_path, capsys):
    path = tmp_path / "report.json"
    assert lab.main(["run", "poppy", "-o", str(path)]) == 0
    before = path.read_bytes()
    report = json.loads(before)
    assert set(report) == {"format", "target", "strategy", "baseline", "trial"}
    assert report["format"] == "winnilab.regression/1"
    assert report["strategy"] == "candidate"
    assert len(report["baseline"]) == len(report["trial"]) == 7
    # Browser JSON may use different formatting and object member order.
    compact = json.loads(json.dumps(report, sort_keys=True))
    rebuilt = asyncio.run(lab.verify(compact))
    assert rebuilt == compact and rebuilt["trial"] is not compact["trial"]
    assert lab.main(["check", str(path)]) == 0
    assert "Trial: 7/7 passed" in capsys.readouterr().out
    with pytest.raises(SystemExit) as error:
        lab.main(["run", "muse", "-o", str(path)])
    assert error.value.code == 2 and path.read_bytes() == before


@pytest.mark.parametrize("strategy", ["baseline", "patch"])
def test_reproducible_failure_is_not_green(tmp_path, capsys, strategy):
    path = tmp_path / "red.json"
    assert lab.main(["run", "muse", "--strategy", strategy, "-o", str(path)]) == 1
    assert lab.main(["verify", str(path)]) == 0
    out = capsys.readouterr().out
    assert "Verified: exact replay" in out and "Calendar changes" in out
    assert lab.main(["check", str(path)]) == 1


def test_green_baseline_is_not_evidence_of_a_fix(tmp_path, monkeypatch, capsys):
    async def green(target, strategy):
        return [dict(service="Service", fault="No fault", summary="Done",
                     events=[], checks={"Correct": True})]

    monkeypatch.setattr(lab, "run_suite", green)
    path = tmp_path / "green.json"
    assert lab.main(["run", "poppy", "-o", str(path)]) == 0
    assert lab.main(["verify", str(path)]) == 0
    assert lab.main(["check", str(path)]) == 1
    assert "no baseline failure" in capsys.readouterr().out


def test_verify_locates_changed_or_missing_fields():
    report = asyncio.run(lab.build("poppy", "candidate"))
    for key, change in [
        ("report.trial[0].checks.Matching receipt", lambda r: r["trial"][0]["checks"].update(
            {"Matching receipt": 1})),  # Python considers True and 1 equal.
        ("report.trial[0].events[0].time", lambda r: r["trial"][0]["events"][0].update(time="1 ms")),
        ("report.trial[0].events", lambda r: r["trial"][0]["events"].pop()),
        ("report.trial[0].summary", lambda r: r["trial"][0].pop("summary")),
        ("report.baseline[0].fault", lambda r: r["baseline"].reverse()),
        ("report.baseline", lambda r: r["baseline"].pop()),
        ("report.trial", lambda r: r.update(trial=tuple(r["trial"]))),
        ("unexpected field", lambda r: r.update(verdict="Pass")),
    ]:
        altered = json.loads(json.dumps(report))
        change(altered)
        with pytest.raises(ValueError) as error:
            asyncio.run(lab.verify(altered))
        assert key in str(error.value)


def test_unknown_inputs_do_not_dispatch(monkeypatch):
    async def denied(*args):
        pytest.fail("Attempted to run an unrecognized case")

    monkeypatch.setattr(lab, "run_suite", denied)
    valid = {"format": lab.FORMAT, "target": "muse", "strategy": "patch"}
    for report in (None, {}, [], {**valid, "format": "other"}, {**valid, "target": ["muse"]},
                   {**valid, "target": "os.path"}, {**valid, "strategy": "my_app.callback"}):
        with pytest.raises(ValueError):
            asyncio.run(lab.verify(report))


def test_cli_rejects_invalid_files(tmp_path):
    path = tmp_path / "invalid.json"
    valid = json.dumps(asyncio.run(lab.build("muse", "candidate"))).encode()
    duplicate = valid.replace(b'"time":', b'"time":"changed","time":', 1)
    assert duplicate != valid and json.loads(duplicate) == json.loads(valid)
    for raw in (b"", b"\xff", duplicate, valid.ljust(lab.MAX_BYTES + 1),
                b"[" * 2000 + b"]" * 2000, b'{"format":"winnilab.regression/1"}'):
        path.write_bytes(raw)
        with pytest.raises(SystemExit) as error:
            lab.main(["check", str(path)])
        assert error.value.code == 2
