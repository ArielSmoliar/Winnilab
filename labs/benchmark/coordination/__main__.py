"""Replay paired team schedules and score collaboration against service records."""
import argparse
import json
from pathlib import Path

from winnilab import bundle
from .audit import report
from .examples import controls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?")
    parser.add_argument("--export", action="store_true", help="write all ten captures and their plan")
    args = parser.parse_args()
    if args.export and args.source:
        parser.error("choose an input file or --export")
    try:
        data = bundle._read(args.source) if args.source else controls()
        result = report(data)
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(data if args.export else result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
