"""Exercise an installed CI check across three revisions of one local function."""
import os
from pathlib import Path
import subprocess
import tempfile

SOURCE = (Path(__file__).resolve().parents[2] / "examples/shopper.py").read_text(encoding="utf-8")


def command(expected, *argv):
    print("$", *argv, flush=True)
    result = subprocess.run(argv, cwd=folder, env={"PATH": os.environ["PATH"]}, timeout=20)
    print("exit", result.returncode, flush=True)
    if result.returncode != expected:
        raise SystemExit(f"Expected exit {expected}, got {result.returncode}")


with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    module = folder / "shopper.py"
    module.write_text(SOURCE, encoding="utf-8")
    command(0, "winnilab-camera", "doctor", "shopper:verify")
    command(1, "winnilab-connect", "camera", "shopper:retry", "--report", "retry.json")
    command(0, "winnilab-camera", "export", "retry.json", "--out", "camera-case.json")
    case = folder / "camera-case.json"
    original = case.read_bytes()
    print(original.decode(), flush=True)
    check = ("winnilab-camera", "check", "shopper:run", "--case", case.name)
    for stage, name, expected in [("duplicate", "retry", 1), ("repair", "verify", 0),
                                  ("revert", "retry", 1)]:
        print(stage, flush=True)
        module.write_text(SOURCE + "\nrun = " + name + "\n", encoding="utf-8")
        command(expected, *check)
        if case.read_bytes() != original:
            raise SystemExit("The check changed the fixture")
    module.write_text("def run(**task): return None\n", encoding="utf-8")
    command(3, *check)
    case.write_bytes(b'{"format":"invalid"}')
    command(2, *check)
