"""Build an untagged release candidate in a clean staging tree. No publishing."""
import argparse
import gzip
from io import BytesIO
from importlib.metadata import version
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

from setuptools.command.build_py import build_py

ROOT = Path(__file__).resolve().parents[1]
PINS = {"build": "1.3.0", "setuptools": "80.9.0", "wheel": "0.45.1",
        "packaging": "25.0", "pyproject_hooks": "1.2.0"}
EPOCH = 1704067200  # 2024-01-01 UTC, fixed even for an untagged checkout
SAMPLES = ("examples/booking/scenario.json", "examples/booking/recordings.json",
           "examples/booking/recordings-real.json", "examples/interventions/return.json",
           "docs/demos/parent.json", "docs/demos/release.json")


class BuildPy(build_py):
    """Copy the same fixtures for ordinary pip installs from a checkout or sdist."""

    def run(self):
        super().run()
        data = Path(self.build_lib) / "winnilab/data"
        data.mkdir(parents=True, exist_ok=True)
        for path in SAMPLES:
            shutil.copyfile(ROOT / path, data / Path(path).name)


def stage(root):
    # An allowlist prevents stale build outputs or local data entering the archives.
    paths = ["LICENSE", "README.md", "README-pypi.md", "pyproject.toml", "MANIFEST.in",
             "tools/build_candidate.py", "tools/check_candidate.py", *SAMPLES]
    for pattern in ("*.py", "evaluator_controls.jsonl", "viewer/*.py", "viewer/*.js", "viewer/*.css", "viewer/*.html", "viewer/winni.png"):
        paths.extend(p.relative_to(ROOT) for p in (ROOT / "src/winnilab").glob(pattern))
    for path in paths:
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, target)
        target.chmod(0o644)
    data = root / "src/winnilab/data"
    data.mkdir()
    for path in SAMPLES:
        shutil.copy(root / path, data)


def normalize_sdist(path):
    # setuptools includes creation time, local uid/gid and subsecond PAX timestamps.
    buffer = BytesIO()
    with tarfile.open(path, "r:gz") as src, gzip.GzipFile(
            filename="", fileobj=buffer, mode="wb", mtime=EPOCH
    ) as compressed, tarfile.open(mode="w", fileobj=compressed) as dest:
        for item in sorted(src, key=lambda member: member.name):
            payload = src.extractfile(item) if item.isfile() else None
            item.uid = item.gid = 0
            item.uname = item.gname = ""
            item.mtime = EPOCH
            item.pax_headers.clear()
            item.mode = 0o755 if item.isdir() else 0o644
            dest.addfile(item, payload)
    path.write_bytes(buffer.getvalue())


def build(out):
    from check_candidate import SDIST, checksums, verify_archives

    for package, pin in PINS.items():
        if version(package) != pin:
            raise SystemExit(f"Build requires {package}=={pin}")
    out = out.resolve()
    with tempfile.TemporaryDirectory() as tmp:
        stage_root = Path(tmp) / "source"
        stage(stage_root)
        dist = Path(tmp) / "dist"
        env = dict(os.environ, SOURCE_DATE_EPOCH=str(EPOCH), PYTHONHASHSEED="0",
                   PIP_NO_INDEX="1", TZ="UTC")
        # By default build creates the sdist, unpacks it, then builds the wheel from it.
        subprocess.run([sys.executable, "-I", "-m", "build", "--no-isolation",
                        "--outdir", str(dist)], cwd=stage_root, env=env, check=True)
        normalize_sdist(dist / SDIST)
        shutil.copyfile(stage_root / "docs/demos/release.json", dist / "release.json")
        verify_archives(dist)
        (dist / "SHA256SUMS").write_bytes(checksums(dist))
        out.mkdir(parents=True, exist_ok=True)
        for path in sorted(dist.iterdir()):
            shutil.copyfile(path, out / path.name)
        print(f"Built candidate in {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=Path("dist"), type=Path)
    build(parser.parse_args().out)
