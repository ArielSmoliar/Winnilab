"""Metered offline adapter exercise. Live adapters require an explicit Python caller."""
import argparse
import json
from pathlib import Path

from . import fixture, plan, report, runner


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["rehearse", "verify"])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--commitment")
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    try:
        seal = args.commitment
        if args.action == "rehearse":
            if seal:
                parser.error("supply a commitment only for verification")
            seal = plan.freeze(args.folder, **fixture.settings())
            runner.run(args.folder, seal)
        elif not seal:
            parser.error("verification requires the retained commitment")
        result = report.verify(args.folder, seal, args.export)
        result.pop("tables", None)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
