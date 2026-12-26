"""Run a scripted comparison or verify a saved action trace without importing user code."""
import argparse
import json
import sys
from pathlib import Path

from .public import VARIANTS, example
from .runner import verify_report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("change", nargs="?", choices=VARIANTS)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--junit", type=Path)
    parser.add_argument("--verify", type=Path)
    parser.add_argument("--require-confirmation", action="store_true")
    parser.add_argument("--max-extra-calls", type=int)
    args = parser.parse_args(argv)
    if (args.change is None) == (args.verify is None):
        parser.error("Choose one example or --verify REPORT.json")
    try:
        if args.verify:
            if args.require_confirmation or args.max_extra_calls is not None:
                parser.error("Verification uses the gates recorded in the report")
            report = verify_report(json.loads(args.verify.read_bytes()))
        else:
            report = example(args.change, require_confirmation=args.require_confirmation,
                             max_extra_calls=args.max_extra_calls)
        if args.json:
            args.json.write_bytes((json.dumps(report.as_dict(), indent=2) + "\n").encode())
        if args.junit:
            args.junit.write_bytes(report.junit().encode())
        print(json.dumps(report.summary()))
        for row in report.rows:
            if row["flags"] or row["change"] in ("improved-unresolved", "unresolved"):
                print(row["scenario_id"], row["change"], *row["flags"])
        return report.exit_code
    except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
        print(f"Invalid comparison: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
