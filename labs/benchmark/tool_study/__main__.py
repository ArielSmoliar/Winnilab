"""Record to a fresh directory or compare to checked-in evidence offline."""
from argparse import ArgumentParser
import json
from pathlib import Path

from .sources import activate, ROOT
from .study import run


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("trees", type=Path)
    parser.add_argument("--record", type=Path, help="write evidence to a NEW directory")
    args = parser.parse_args()
    activate(args.trees)
    report, times = run()
    if args.record:
        args.record.mkdir(parents=True, exist_ok=False)
        for filename, data in (("results.json", report), ("timings_ns.json", times)):
            (args.record / filename).write_text(json.dumps(data, indent=2) + "\n")
    elif json.loads((ROOT / "results.json").read_text()) != json.loads(json.dumps(report)):
        raise SystemExit("Saved detector evidence does not match the replay")
    for arm, data in report["arms"].items():
        print(arm, data["counts"])


if __name__ == "__main__":
    main()
