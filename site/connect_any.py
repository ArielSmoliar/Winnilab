"""Package a deterministic, local decision kit and exercise its beginner path."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent


def build(out):
    kit = out / "winnilab-connect.zip"
    names = ["connect_agent.py", "starters.py", "example_mcp.py", "my_agent.py", "README.md"]
    with ZipFile(kit, "w") as archive:
        for name in [*names, "LICENSE"]:
            source = HERE.parent / name if name == "LICENSE" else HERE / "connect_kit" / name
            archive.writestr(ZipInfo(name), source.read_bytes(), compress_type=ZIP_DEFLATED)
    reports = {}
    with TemporaryDirectory() as folder, ZipFile(kit) as archive:
        archive.extractall(folder)
        for task in ("refund", "booking", "message"):
            reports[task] = {}
            for variant, flags, status in (("before", [], 1), ("after", ["--repair"], 0)):
                name = f"{task}-{variant}.json"
                run = subprocess.run([sys.executable, "-B", "connect_agent.py", "python", task,
                                      *flags, "--out", name], cwd=folder, capture_output=True, timeout=20)
                if run.returncode != status:
                    raise ValueError(f"Unexpected {task} example: {run.stdout!r} {run.stderr!r}")
                reports[task][variant] = json.loads((Path(folder) / name).read_text(encoding="utf-8"))
    return json.dumps(reports, separators=(",", ":"))
