"""Exercise installed CLI exit codes on fixed fictional inputs, with no remote destination."""
import argparse
import json
from pathlib import Path
import subprocess
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent / "examples"
EXPECTED = {
    "baseline": (1, "verified", "fail", "failure"),
    "repair": (0, "verified", "pass", None),
    "invalid": (2, "invalid", "invalid", "error"),
    "missing": (3, "inconclusive", "inconclusive", "skipped"),
    "missed": (3, "verified", "inconclusive", "skipped"),
}


def verify(directory):
    directory.mkdir(mode=0o700)
    trace = HERE / "providers/langsmith.json"
    ledger = HERE / "studio/ledger.json"
    for name, (code, fidelity, verdict, node) in EXPECTED.items():
        args = ["--provider", "langsmith", str(trace)]
        if name != "missing":
            args.append(str(ledger))
        if name == "missed":
            args = [str(HERE / "studio/trace.json"), str(ledger), "--operation", "operation-2"]
        report = directory / f"{name}.json"
        subprocess.run(["winnilab-incident", "fork", *args, "-o", report], check=True,
                       stdout=subprocess.DEVNULL, timeout=20)
        if name == "invalid":
            changed = json.loads(report.read_bytes())
            changed["baseline"]["verdict"] = "pass"
            report.write_text(json.dumps(changed), encoding="utf-8")
        branch = "baseline" if name == "baseline" else "repair"
        folder = directory / name
        run = subprocess.run(["winnilab-incident", "feedback", report, *args, "--branch", branch,
                              "--out-dir", folder], stdout=subprocess.PIPE, timeout=20)
        row = json.loads((folder / "result.json").read_bytes())
        case = ET.parse(folder / "junit.xml").getroot().find("testcase")
        if (run.returncode != code or json.loads(run.stdout) != row
                or row["exit_code"] != code or row["verdict"] != verdict
                or row["replay_fidelity"] != fidelity or case is None
                or [item.tag for item in case] != ([node] if node else [])):
            raise SystemExit(f"Mismatch for {name}")
        print(f"{name:9} exit {code}  replay {fidelity:12}  business {verdict}  {row['reason']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    verify(parser.parse_args().directory)
