"""Exercise the installed CLI from outside Winnilab, with only one added test file."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
CLI = Path(sys.executable).with_name("winnilab-connect")


def check(sdk):
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp)
        src = project / "agents11"
        shutil.copytree(HERE / "agents11", src, ignore=shutil.ignore_patterns("__pycache__"))
        original = {p.name: p.read_bytes() for p in src.iterdir()}
        case = json.loads((HERE / "connect.json").read_text())
        case["agent"] = f"agents11.{sdk}_app:run"
        target = project / "tests/trial.json"
        target.parent.mkdir()
        env = {k: v for k, v in os.environ.items() if k in {"PATH", "HOME", "TMPDIR", "LANG"}}
        env["PYTHONDONTWRITEBYTECODE"] = "1"

        def invoke(*args, expected=0):
            result = subprocess.run([str(CLI), *args], cwd=project, env=env, timeout=90,
                                    text=True, capture_output=True)
            if result.returncode != expected:
                raise RuntimeError((sdk, args, result.returncode, result.stdout, result.stderr))
            return result.stdout

        start = time.monotonic()
        invoke("init", case["agent"], "--kwargs", json.dumps(case["kwargs"]),
               "--fault", "lost_reply", "--out", str(target))
        if json.loads(target.read_text()) != case:
            raise ValueError("Generated configuration differs from the sample")
        if json.loads(invoke("preview", str(target))) != case:
            raise ValueError("Preview disagrees with submitted configuration")
        for name, policy, fault, code in (
            ("before", "naive", case["fault"], 1),
            ("after", "safe", case["fault"], 0),
            ("normal", "naive", None, 0),
        ):
            target.write_text(json.dumps(dict(case, kwargs={"policy": policy}, fault=fault)))
            report = project / f"{name}.json"
            invoke("run", str(target), "--report", str(report), expected=code)
            data = json.loads(report.read_text())
            if name == "before":
                print(f"{sdk}: init, preview and first verdict in {time.monotonic()-start:.2f}s (automated, installed)")
            expected_ledger = [dict(case["expected"], receipt=f"R-{i+1}") for i in range(1 + code)]
            if (data["ledger"] != expected_ledger or data["fired"] != bool(fault)
                    or data["result"]["receipt"] != expected_ledger[-1]["receipt"]
                    or data["verdict"] != ("fail" if code else "pass")):
                raise ValueError((sdk, name, data))
        if {p.name: p.read_bytes() for p in src.iterdir()} != original:
            raise ValueError(f"{sdk}: application changed")
        print(f"{sdk}: failing control, fix and normal delivery verified. No application edits.")


if __name__ == "__main__":
    for name in ("adk", "openai", "anthropic"):
        check(name)
