"""Replay the 15 registered pilot conditions locally or audit a normalized export."""
import argparse
import json
from pathlib import Path

from .audit import VERSION, report


def pilot():
    from .normalize import normalize
    from labs.benchmark.controls.suite import digest, prepare, run
    from labs.benchmark.protocol.compare import coverage, frozen

    roster, records = [], []
    plan = prepare("0" * 64)
    cases = {c["evaluator"]["task_id"]: c["evaluator"] for c in plan["assignments"]}
    registered = coverage(frozen())
    for row in run(plan, digest(plan))["records"]:
        case = cases[row["task_id"]]
        manifest = case["manifest"]
        if (manifest["family_id"] not in ("shopping", "reservations", "refunds")
                or manifest["scenario_id"] not in registered):
            continue
        intent, record = normalize(case, case["roster"][row["policy"]], row["evidence"])
        roster.append(intent)
        records.append(record)
    return dict(version=VERSION, assignments=roster, records=records)


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate JSON field")
    return dict(pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?")
    parser.add_argument("--export-pilot", action="store_true")
    args = parser.parse_args()
    if args.source and args.export_pilot:
        parser.error("export accepts no input")
    try:
        doc = json.loads(args.source.read_bytes(), object_pairs_hook=unique) if args.source else pilot()
        if not isinstance(doc, dict) or set(doc) != {"version", "assignments", "records"} or doc["version"] != VERSION:
            raise ValueError("expected winnilab-effects/1 assignments and records")
        result = report(doc["assignments"], doc["records"])
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(doc if args.export_pilot else result, indent=2))
    return 1 if result["evidence_errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
