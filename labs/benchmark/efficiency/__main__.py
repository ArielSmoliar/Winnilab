"""Measure a pilot directory or a normalized usage file."""
import argparse
import json
from pathlib import Path

from winnilab.bundle import decode
from .pilot import journal
from .report import report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    path = cli.parse_args().source
    try:
        if path.is_dir():
            result = journal(path)
        else:
            data = decode(path.read_bytes())
            if data["format"] != "winnilab-usage/1":
                raise ValueError("unknown usage version")
            result = report(data["assignments"], data["attempts"])
    except (OSError, TypeError, KeyError, ValueError):
        cli.error("inconsistent journal or usage file")
    print(json.dumps(result, indent=2, allow_nan=False, sort_keys=True))


if __name__ == "__main__":
    main()
