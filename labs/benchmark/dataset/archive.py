"""Build the reproducible benchmark v1.2 archive from the matching checkout."""
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from labs.benchmark import evaluators
from labs.benchmark.replay import case, timing, viewer
from winnilab import benchmark

from .export import FILES, HERE, ROOT, build
from .replays import verify_files


def package(out):
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    out.mkdir(parents=True, exist_ok=True)
    archive = out / "winnilab-benchmark-v1.2.zip"
    with TemporaryDirectory() as folder:
        path = Path(folder)
        build(path, "v1.2", commit)
        files = {name: (path / name).read_bytes() for name in FILES}
    verify_files(files.__getitem__)
    files["START-HERE.md"] = (HERE / "v1.2.md").read_bytes()
    files["GUIDE.md"] = (evaluators.HERE / "README.md").read_bytes()
    files["evaluator.html"] = evaluators.render().encode()
    for family in case.FAMILIES:
        files[f"replays/{family}.html"] = viewer.render(case.export(family)).encode()
    files["replays/timing.html"] = timing.render().encode()
    for name in ("__init__.py", "benchmark.py", "evaluator_controls.jsonl"):
        files[f"winnilab/{name}"] = (ROOT / "src/winnilab" / name).read_bytes()
    for name, rule in benchmark.RULES.items():
        files[f"reports/{name}.json"] = benchmark.evaluate(rule).to_json().encode()
    files["SHA256SUMS"] = "".join(f"{sha256(data).hexdigest()}  {name}\n"
                                  for name, data in sorted(files.items())).encode()
    with ZipFile(archive, "w") as bundle:
        for name, data in sorted(files.items()):
            info = ZipInfo(name)
            info.external_attr = 0o100644 << 16
            bundle.writestr(info, data, compress_type=ZIP_DEFLATED)
    digest = sha256(archive.read_bytes()).hexdigest()
    (out / "SHA256SUMS").write_text(f"{digest}  {archive.name}\n", encoding="utf-8")
    print(archive, digest)


if __name__ == "__main__":
    package(ROOT / "dist/benchmark-v1.2")
