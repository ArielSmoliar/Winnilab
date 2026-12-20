"""Audit reviewed claim records or the final answers of a verified pilot."""
import argparse
import json
from pathlib import Path

from winnilab.bundle import decode
from .audit import audit
from .pilot import project


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", nargs="?", type=Path, default=Path(__file__).with_name("fixtures.json"))
    cli.add_argument("--export", action="store_true", help="print the redacted pilot projection")
    args = cli.parse_args()
    try:
        if args.source.is_dir():
            data = dict(format="winnilab-claim-input/1", records=project(args.source))
        else:
            if args.export:
                cli.error("export requires a verified pilot directory")
            data = decode(args.source.read_bytes())
            if data["format"] != "winnilab-claim-input/1":
                raise ValueError("unknown input format")
        result = audit(data["records"])
    except (TypeError, ValueError, OSError, KeyError):
        cli.error("invalid claim records or unverified pilot")
    print(json.dumps(data if args.export else result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
