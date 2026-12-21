"""Build a shareable fictional support review or rerun one exported regression."""
import argparse
from pathlib import Path

from winnilab import bundle
from . import files, forks


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for action in ("export", "verify"):
        command = commands.add_parser(action)
        command.add_argument("folder", type=Path)
    check = commands.add_parser("check")
    check.add_argument("regression", type=Path)
    check.add_argument("--branch", choices=("baseline", "repair"), required=True)
    options = parser.parse_args(argv)
    try:
        if options.command == "check":
            code = forks.check(bundle._read(options.regression), options.branch)
            print("Regression failed" if code else "Verified repair against a fresh run")
            return code
        outputs = files()
        if options.command == "export":
            options.folder.mkdir(mode=0o700)
        for name, text in outputs.items():
            path = options.folder / name
            if options.command == "export":
                with path.open("xb") as stream:
                    stream.write(text.encode())
            elif path.read_bytes() != text.encode():
                raise ValueError("report mismatch")
            print(name)
        return 0
    except forks.MissedTrigger:
        print("Required support failure was not exercised")
        return 3
    except (ValueError, KeyError, OSError, RecursionError, TypeError):
        parser.error("Check the report version, evidence and path. Export needs a new folder.")


if __name__ == "__main__":
    raise SystemExit(main())
