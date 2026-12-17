"""Run the actual generated files in a new interpreter, before and after one edit."""
import json
import os
import py_compile
from pathlib import Path
import subprocess
import sys

import pytest

import bring
import winnilab
from bring import starter

SDK_EDIT = ('return "retry-28"', 'return original_key', 8, 3, "Late arrival")
TRIALS = {
    "poppy": ('return "commit"', 'return "replay"', 7, 1, "Lost confirmation"),
    "muse": ('view["morning"]', 'view["current"]', 4, 3, "Permission revoked"),
    "adk": SDK_EDIT, "openai": SDK_EDIT, "anthropic": SDK_EDIT,
}


def execute(folder, filename):
    paths = [str(Path(package.__file__).resolve().parents[1]) for package in (bring, winnilab)]
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(paths), OPENAI_AGENTS_DISABLE_TRACING="1")
    for key in ("OPENAI_API_KEY", "GOOGLE_API_KEY", "GEMINI_API_KEY", "ANTHROPIC_API_KEY"):
        env.pop(key, None)
    return subprocess.run(
        [sys.executable, "test_policy.py", "--report", filename],
        text=True, cwd=folder, env=env, capture_output=True, timeout=80,
    )


@pytest.mark.parametrize("target", TRIALS)
def test_edit_one_decision(target, tmp_path, monkeypatch):
    folder = tmp_path / "my trial"
    monkeypatch.setattr(sys, "argv", ["winnilab-start", target, str(folder)])
    starter.main()
    content = starter.files(target)
    assert {p.name: p.read_text() for p in folder.iterdir()} == content
    before, after, count, failed, symptom = TRIALS[target]
    assert before in content["README.md"] and after in content["README.md"]
    assert content["policy.py"].count(before) == 1

    for fixed in (False, True):
        if fixed:
            (folder / "policy.py").write_text(content["policy.py"].replace(before, after))
        filename = "after.json" if fixed else "before.json"
        run = execute(folder, filename)
        assert run.returncode == (0 if fixed else 1), run.stderr
        data = json.loads((folder / filename).read_text())
        assert set(data) == {"format", "target", "trial"}
        assert data["format"] == "winnilab.local/1" and data["target"] == target
        assert len(data["trial"]) == count
        failures = [row for row in data["trial"] if not all(row["checks"].values())]
        assert len(failures) == (0 if fixed else failed)
        assert f"{count - len(failures)}/{count} passed" in run.stdout
        if not fixed:
            assert symptom in run.stdout
        if target == "poppy":
            lost = next(r for r in data["trial"] if r["fault"] == "Lost confirmation")
            assert ("$198" if fixed else "$396") in lost["summary"]


def test_same_size_edit_ignores_cached_policy(tmp_path):
    for name, text in starter.files("poppy").items():
        (tmp_path / name).write_text(text)
    policy = tmp_path / "policy.py"
    stamp = policy.stat()
    py_compile.compile(str(policy), doraise=True,
                       invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP)
    policy.write_text(policy.read_text().replace('return "commit"', 'return "replay"'))
    os.utime(policy, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    assert policy.stat().st_size == stamp.st_size
    result = execute(tmp_path, "after.json")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "7/7 passed" in result.stdout


def test_refuse_existing_directory_or_report(tmp_path, monkeypatch):
    existing = tmp_path / "before.json"
    existing.write_text("keep me")
    monkeypatch.setattr(sys, "argv", ["winnilab-start", "poppy", str(tmp_path)])
    with pytest.raises(SystemExit) as err:
        starter.main()
    assert err.value.code == 2 and list(tmp_path.iterdir()) == [existing]
    monkeypatch.setattr(sys, "argv", ["test_policy.py", "--report", str(existing)])
    with pytest.raises(SystemExit) as err:
        starter.run_test("muse", {"decide": lambda view: "book"})
    assert err.value.code == 2 and existing.read_text() == "keep me"


def test_unknown_or_missing_policy_fails_closed():
    with pytest.raises(ValueError, match="Unknown target"):
        starter.files("../oops")
    with pytest.raises(ValueError, match="policy function"):
        starter.check("poppy", {})


@pytest.mark.parametrize("change", ["missing", "empty", "green", "control"])
def test_reject_incomplete_or_misleading_baseline(monkeypatch, change):
    run = starter.run_suite

    async def altered(target, strategy, **kw):
        rows = await run(target, strategy, **kw)
        if strategy == "baseline":
            if change == "missing":
                rows.pop()
            elif change == "empty":
                rows[0]["checks"].clear()
            elif change == "green":
                for row in rows:
                    row["checks"] = dict.fromkeys(row["checks"], True)
            else:
                rows[0]["checks"]["Honor permission"] = False
        return rows

    monkeypatch.setattr(starter, "run_suite", altered)
    with pytest.raises(ValueError):
        starter.check("muse", {"decide": lambda view: "book"})
