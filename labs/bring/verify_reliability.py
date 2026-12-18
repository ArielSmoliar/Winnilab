"""Execute the M21 examples and compare them to the public browser evidence."""
import argparse
import json
from pathlib import Path

from bring.reliability import compare
from bring.service import OPERATIONS
from bring.studio import render

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "docs/demos"


def collect():
    base = json.loads((HERE / "connect.json").read_text())
    fixed = json.loads((HERE / "candidate.json").read_text())
    reports = []
    for sdk in ("adk", "openai", "anthropic"):
        name = f"agents11.{sdk}_app:run"
        for kind in ("lost_reply", "stale_read", "delayed_reply", "before_commit", "normal"):
            fault = None if kind == "normal" else dict(kind=kind, operation=OPERATIONS[kind], attempt=1)
            if kind == "delayed_reply":
                fault["delay_ms"] = 150
            for after in (2, 1):
                report = compare(dict(base, agent=name, fault=fault), dict(fixed, agent=name, fault=fault), after)
                expected = "pass" if kind in ("before_commit", "normal") else "fail"
                assert report["baseline"]["verdict"] == expected
                assert report["candidate"]["verdict"] == "pass"
                assert report["candidate"]["fired"] == (kind != "normal")
                reports.append(report)
    return reports


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--preview", type=Path)
    args = parser.parse_args()
    reports = collect()
    if args.preview:
        args.preview.write_text(render(reports), encoding="utf-8")
    else:
        for name, data in [("m21.html", render(reports)),
                           ("m21.json", json.dumps(reports[0], indent=2, sort_keys=True) + "\n")]:
            if args.write:
                (OUT / name).write_bytes(data.encode())
            elif (OUT / name).read_bytes() != data.encode():
                raise SystemExit(f"Saved demo differs from recomputed {name}")
    print(f"Verified {len(reports)} pairs across 3 SDKs, 5 conditions and 2 checkpoints.")
