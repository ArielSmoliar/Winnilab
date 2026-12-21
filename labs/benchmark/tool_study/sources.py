"""Acquire three pinned public trees once. Measurement checks clean trees offline."""
import importlib.metadata
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parent
PLAN = json.loads((ROOT / "selection.json").read_text())


def git(directory, *args):
    return subprocess.check_output(["git", "-C", directory, *args], text=True).strip()


def fetch(folder):
    folder.mkdir(parents=True, exist_ok=False)
    for arm, (repo, commit) in PLAN["sources"].items():
        start = perf_counter_ns()
        tree = folder / arm
        tree.mkdir()
        git(tree, "init", "-q")
        git(tree, "fetch", "-q", "--depth=1", "https://github.com/" + repo + ".git", commit)
        git(tree, "checkout", "-q", "--detach", commit)
        print(arm, commit, (perf_counter_ns() - start) // 1000, "us", flush=True)


def activate(folder):
    for line in (ROOT / "requirements.txt").read_text().splitlines():
        name, expected = line.split("==")
        if importlib.metadata.version(name) != expected:
            raise ValueError(f"Expected {line}")
    for arm, (_, commit) in PLAN["sources"].items():
        tree = folder.resolve() / arm
        if git(tree, "rev-parse", "HEAD") != commit or git(tree, "status", "--porcelain"):
            raise ValueError(f"Expected clean tree at {commit} for {arm}")
        sys.path.insert(0, str(tree if arm == "firedrill" else tree / "src"))


if __name__ == "__main__":
    fetch(Path(sys.argv[1]))
