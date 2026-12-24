"""Check the private study record or rehearse a fictional rollback. No access granted."""
import argparse
from datetime import date, datetime, timezone
import json
from pathlib import Path

from ... import calibration
from .. import rollback
from . import HERE, ReviewError, check


def read(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError
    return calibration.read(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    drill_cmd = commands.add_parser("rehearse")
    drill_cmd.add_argument("--export-plan", type=Path)
    review = commands.add_parser("check")
    review.add_argument("record", type=Path)
    review.add_argument("--expect-digest")
    review.add_argument("--export-plan", type=Path)
    args = parser.parse_args(argv)
    try:
        plan = read(args.export_plan) if args.export_plan else None
        if args.export_plan and type(plan) is not dict:
            raise ValueError
        if args.action == "rehearse":
            result = check(calibration.read(HERE / "rehearsal.json"), date(2027, 1, 2),
                           rehearsal=True, export_plan=plan)
            drill = rollback()
            result["drill"] = {k: drill[k] for k in
                               ("blocked", "outbound_writes", "human_only_after_stop")}
        else:
            result = check(read(args.record), datetime.now(timezone.utc).date(), export_plan=plan)
            if args.expect_digest is not None and result["digest"] != args.expect_digest:
                parser.error("Review record changed. Stop and check the original commitment.")
    except ReviewError as error:
        parser.error(str(error))
    except (OSError, TypeError, ValueError, RecursionError):
        parser.error("Check the private review fields, roles, dates and study plan. Keep human handling.")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
