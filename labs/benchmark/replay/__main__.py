"""Export a fictional regression, open a verified case in Studio or check a branch."""
import argparse
from pathlib import Path

from winnilab import bundle
from .case import BRANCHES, FAMILIES, MissedTrigger, check, export
from .viewer import render


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    save = commands.add_parser("export")
    save.add_argument("family", choices=FAMILIES)
    save.add_argument("-o", required=True, type=Path)
    save.add_argument("--pilot", type=Path, help="verify a saved offline pilot and select its duplicate")
    save.add_argument("--adapter", choices=("python", "http"), default="python")
    save.add_argument("--html", type=Path)
    view = commands.add_parser("view")
    view.add_argument("case", type=Path)
    view.add_argument("-o", required=True, type=Path)
    test = commands.add_parser("check")
    test.add_argument("case", type=Path)
    test.add_argument("--branch", choices=BRANCHES, required=True)
    test.add_argument("--without-stale", action="store_true", help="negative control for trigger coverage")
    options = parser.parse_args(argv)
    try:
        if options.command == "export":
            data = export(options.family, options.pilot, options.adapter)
            with options.o.open("xb") as stream:
                stream.write(bundle.canonical(data) + b"\n")
            html = options.html
        else:
            data = bundle._read(options.case)
            if options.command == "check":
                code = check(data, options.branch, options.without_stale)
                print({0: "Confirmed exactly once", 1: "Regression failed", 3: "Missed stale lookup"}[code])
                return code
            html = options.o
        if html:
            contents = render(data)
            with html.open("x", encoding="utf-8") as stream:
                stream.write(contents)
        return 0
    except MissedTrigger:
        print("Missed benchmark fault")
        return 3
    except (KeyError, TypeError, ValueError, OSError, RecursionError):
        parser.error("Invalid or changed evidence, unreadable source or output already exists")


if __name__ == "__main__":
    raise SystemExit(main())
