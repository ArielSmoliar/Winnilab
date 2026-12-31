"""Export or independently rebuild the fictional support decision dashboard."""
import argparse
from pathlib import Path

from . import export, verify


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("export", "verify"))
    parser.add_argument("folder", type=Path)
    args = parser.parse_args(argv)
    try:
        (export if args.action == "export" else verify)(args.folder)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print("dashboard.html and dashboard.json", "verified" if args.action == "verify" else "written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
