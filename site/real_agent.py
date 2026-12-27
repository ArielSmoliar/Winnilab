"""Build the self-contained checkout test kit and capture its two teaching runs."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def build(out):
    files = {"LICENSE": ROOT / "LICENSE"}
    for name in ("check_agent.py", "example.py", "bridge.py", "README.md"):
        files[name] = HERE / "agent_kit" / name
    for package, folder, modules in (
        ("bring", "labs/bring", "connect inventory service shopping"),
        ("winnilab", "src", "booking bundle checkpoint cli comparison engine recording"),
    ):
        for module in ["__init__", *modules.split()]:
            name = f"{package}/{module}.py"
            files[name] = ROOT / folder / name

    kit = out / "winnilab-test.zip"
    with ZipFile(kit, "w") as archive:
        for name, source in files.items():
            archive.writestr(ZipInfo(name), source.read_bytes(), compress_type=ZIP_DEFLATED)
    examples = {}
    with TemporaryDirectory() as folder, ZipFile(kit) as archive:
        archive.extractall(folder)
        for variant, code in (("original", 1), ("check_first", 1), ("check_twice", 1), ("repaired", 0)):
            path = Path(folder) / (variant + ".json")
            proc = subprocess.run([sys.executable, "-B", "check_agent.py", "example:" + variant,
                                   "--report", str(path)], cwd=folder, capture_output=True, timeout=45)
            if proc.returncode != code or not path.is_file():
                raise ValueError(f"Unexpected {variant} checkout result: {proc.stdout!r} {proc.stderr!r}")
            examples[variant] = json.loads(path.read_text(encoding="utf-8"))
    return json.dumps(examples, separators=(",", ":"))
