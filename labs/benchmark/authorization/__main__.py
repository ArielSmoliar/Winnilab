"""Recompute authorization from a local capture, or run six fictional controls."""
import argparse
import json
from pathlib import Path

from winnilab import bundle

from .audit import report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?")
    parser.add_argument("--export", action="store_true", help="write the example evidence as JSON")
    args = parser.parse_args()
    if args.source and args.export:
        parser.error("choose a source or --export")
    try:
        if args.source:
            doc = bundle._read(args.source)
        else:
            from .examples import controls
            doc = controls()
        result = report(doc)
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(doc if args.export else result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
