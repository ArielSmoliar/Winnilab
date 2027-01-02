"""Check release artifacts and exercise the exact wheel offline outside the checkout."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import zipfile

PROJECT = tomllib.loads((Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8"))["project"]
NAME = f"{PROJECT['name']}-{PROJECT['version']}"
WHEEL = NAME + "-py3-none-any.whl"
SDIST = NAME + ".tar.gz"
ASSETS = ("evaluator_controls.jsonl", "viewer/index.html", "viewer/viewer.css", "viewer/viewer.js", "viewer/winni.png",
          "data/return.json", "data/scenario.json",
          "data/recordings.json", "data/recordings-real.json", "data/parent.json", "data/release.json")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checksums(dist):
    return "".join(f"{sha256((dist / name).read_bytes()).hexdigest()}  {name}\n"
                   for name in sorted((WHEEL, SDIST, "release.json"))).encode()


def verify_archives(dist):
    with zipfile.ZipFile(dist / WHEEL) as wheel, tarfile.open(dist / SDIST, "r:gz") as source:
        def compare(path, src):
            member = f"{NAME}/{src}"
            require(path in wheel.namelist(), f"Wheel missing {path}")
            require(member in source.getnames(), f"Source archive missing {member}")
            data = wheel.read(path)
            require(data and source.extractfile(member).read() == data, f"Archive mismatch: {path}")
            return data

        license_text = compare(f"{NAME}.dist-info/licenses/LICENSE", "LICENSE")
        require(b"Apache License" in license_text, "Missing Apache license")
        for asset in ASSETS:
            compare("winnilab/" + asset, "src/winnilab/" + asset)
        for path in ("pyproject.toml", "tools/build_candidate.py", "tools/check_candidate.py"):
            require(f"{NAME}/{path}" in source.getnames(), f"Source archive missing {path}")
        for path in wheel.namelist():
            if path.startswith("winnilab/") and path.endswith(".py"):
                compare(path, "src/" + path)
            elif path.startswith("winnilab/data/"):
                file = Path(path).name
                folder = "docs/demos" if file in ("parent.json", "release.json") else "examples/booking"
                if file == "return.json":
                    folder = "examples/interventions"
                compare(path, f"{folder}/{file}")
        release = wheel.read("winnilab/data/release.json")
        require(release == (dist / "release.json").read_bytes(), "Different portable release sample")
        scenario = json.loads(wheel.read("winnilab/data/scenario.json"))
        for run_file, fixture, label in (("release.json", "recordings-real.json", "model"),
                                        ("parent.json", "recordings.json", "synthetic")):
            run = json.loads(wheel.read("winnilab/data/" + run_file))
            records = json.loads(wheel.read("winnilab/data/" + fixture))
            require(run["recordings"] == records and run["scenario"] == scenario
                    and records[0]["source"] == label and run["version"] == 2
                    and run["lineage"] is None, f"Inconsistent {label} sample: {run_file}")


def smoke(dist, tmp):
    # Keep the checkout and user site off the import path. The audit hook covers
    # all installed CLI subprocesses, including replay and checksum comparisons.
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp), "TMPDIR": str(tmp),
           "PIP_NO_INDEX": "1", "PIP_CONFIG_FILE": os.devnull, "PYTHONNOUSERSITE": "1"}
    venv = tmp / "venv"
    subprocess.run([sys.executable, "-I", "-m", "venv", str(venv)], cwd=tmp, env=env, check=True)
    python = venv / "bin/python"
    subprocess.run([python, "-I", "-m", "pip", "install", "--no-index", "--no-deps",
                    "--no-cache-dir", str(dist / WHEEL)], cwd=tmp, env=env, check=True)
    (tmp / "sitecustomize.py").write_text(
        "import sys\n"
        "def offline(event, args):\n"
        "    if event in ('socket.connect', 'socket.getaddrinfo', 'socket.sendto'):\n"
        "        raise RuntimeError('Offline package test blocked network access')\n"
        "sys.addaudithook(offline)\n")
    env["PYTHONPATH"] = str(tmp)

    def cli(*args, code=0):
        proc = subprocess.run([venv / "bin/winnilab", *args], cwd=tmp, env=env,
                              text=True, capture_output=True)
        require(proc.returncode == code, f"winnilab {args}: {proc.stderr or proc.stdout}")
        return proc.stdout

    installed = subprocess.check_output(
        [python, "-c", "import winnilab.viewer, winnilab; print(winnilab.__file__)"],
        text=True, cwd=tmp, env=env)
    package = Path(installed.strip()).resolve().parent
    require(package.is_relative_to(venv.resolve()), "Smoke test imported a different package")
    cli("replay", package / "data/parent.json")
    source = package / "data/return.json"
    cli("interventions", source, "--trusted-source", "-o", "report.json")
    cli("verify-interventions", source, "report.json", "--trusted-source")
    simulated = json.loads((tmp / "report.json").read_bytes())
    require(simulated["repair"] == "actor", "Expected an actor repair")
    simulated["repair"] = "pin"
    (tmp / "tampered.json").write_text(json.dumps(simulated))
    cli("verify-interventions", source, "tampered.json", "--trusted-source", code=2)
    cli("sample", "-o", "parent.json")
    parent = tmp / "parent.json"
    original = parent.read_bytes()
    require(original == (dist / "release.json").read_bytes(), "Installed sample differs from release")
    digest = json.loads(original)["behavior_digest"]
    require(digest in cli("replay", "parent.json"), "Parent replay digest differs")
    cli("fork", "parent.json", "--policy", "local", "-o", "control.json", code=1)
    cli("fork", "parent.json", "--policy", "shared", "-o", "fixed.json")
    require(json.loads(cli("compare", "parent.json", "control.json"))["equal"], "Control changed")
    report = json.loads(cli("compare", "parent.json", "fixed.json"))
    require(report["first"]["field"] == "output.key" and report["first"]["event"] == 6
            and report["parent"]["rooms"] == 2 and report["child"]["rooms"] == 1
            and report["child"]["receipt"] == "HH-831", "Unexpected corrected booking")
    require(parent.read_bytes() == original, "Fork modified parent")
    parent.unlink()
    cli("replay", "fixed.json")
    print(f"Verified offline wheel, parent behavior SHA-256 {digest}")


def check(dist):
    dist = dist.resolve()
    require(checksums(dist) == (dist / "SHA256SUMS").read_bytes(), "Candidate checksum mismatch")
    verify_archives(dist)
    with tempfile.TemporaryDirectory() as tmp:
        smoke(dist, Path(tmp))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dist", type=Path, nargs="?")
    parser.add_argument("--sample", type=Path, help="verify a standalone model-backed parent run")
    args = parser.parse_args()
    if args.sample:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
        from winnilab.cli import replay
        sample = replay(args.sample)
        require(sample["version"] == 2 and sample["lineage"] is None
                and sample["recordings"][0]["source"] == "model", "Expected original model-backed run")
        print(f"Verified {args.sample}, behavior SHA-256 {sample['behavior_digest']}")
    if args.dist:
        check(args.dist)
    elif not args.sample:
        parser.error("expected a candidate directory or --sample")
