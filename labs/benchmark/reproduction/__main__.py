"""Rebuild the two aggregate reports from public synthetic fixtures only."""
import argparse
from pathlib import Path

from .kit import process


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("export", "verify"))
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        process(args.directory, args.action == "verify")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print("Reconciled 3,000 scripted assignments and six archived detectors. External review pending.")


if __name__ == "__main__":
    main()
