"""Rehearse or verify the read-only fictional support review."""
import argparse
from pathlib import Path

from .. import pilot
from . import package, protocol


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("freeze")
    for action in ("export", "verify"):
        cmd = commands.add_parser(action)
        cmd.add_argument("commitment")
        cmd.add_argument("folder", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.action == "freeze":
            print(pilot.digest(protocol()[0]))
            return 0
        files = package(args.commitment)
        if args.action == "export":
            args.folder.mkdir(mode=0o700)
        elif {p.name for p in args.folder.iterdir()} != set(files):
            raise ValueError("Unexpected evidence set")
        for name, content in files.items():
            path = args.folder / name
            if args.action == "export":
                with path.open("xb") as target:
                    target.write(content)
            else:
                if path.is_symlink() or not path.is_file():
                    raise ValueError("Expected regular files")
                with path.open("rb") as source:
                    if source.read(len(content)+1) != content:
                        raise ValueError("Rehearsal mismatch")
        print("Fictional shadow rehearsal complete. Partner review pending. Human handling only.")
        return 0
    except (ValueError, OSError, KeyError, TypeError):
        parser.error("Check the frozen plan and rehearsal evidence. Export needs a new folder.")


if __name__ == "__main__":
    raise SystemExit(main())
