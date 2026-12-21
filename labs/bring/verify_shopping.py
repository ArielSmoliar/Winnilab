"""Smoke-test the installed console command outside the repository."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from bring.shopping import verify

with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    shutil.copy(Path(__file__).resolve().parents[2] / "examples/shopper.py", folder)
    (folder / "myshop.py").write_text("""def run(*, checkout, find_order, **task):
    reply = checkout(**task)
    if reply.get("status") == "timeout":
        reply = find_order(task["order"])
        if not reply["receipt"]:
            reply = find_order(task["order"])
    return reply
""")
    for agent, flags, code, count in [
        ("shopper:retry", [], 1, 2), ("shopper:verify", [], 0, 1),
        ("shopper:retry", ["--idempotent"], 0, 1), ("myshop:run", [], 0, 1),
        ("myshop:run", ["--normal"], 0, 1),
    ]:
        report = folder / (agent.replace(":", "-") + "".join(flags) + ".json")
        result = subprocess.run(["winnilab-connect", "camera", agent, *flags, "--report", report.name],
                                cwd=folder, env={"PATH": os.environ["PATH"]}, timeout=20)
        if result.returncode != code:
            raise SystemExit(f"{agent} returned {result.returncode}, expected {code}")
        record = json.loads(report.read_bytes())
        verify(record)
        if record["effects"] != count:
            raise SystemExit(f"Wrong checkout count for {agent}")
