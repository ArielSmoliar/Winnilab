"""Offline, scripted workflows on the Python and loopback HTTP adapters."""
import argparse
from pathlib import Path

from winnilab.bundle import canonical

from .catalog import SUITES, catalog
from .run import fork, run, summary, verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=(*SUITES, "all"), default="business")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save", type=Path, help="new evaluator-only evidence file")
    mode.add_argument("--verify", type=Path, help="replay the suite recorded in this file")
    mode.add_argument("--catalog", action="store_true", help="print private compiled cases")
    mode.add_argument("--fork", action="store_true", help="repair the restricted attachment")
    args = parser.parse_args()
    try:
        if args.catalog:
            result = {name: catalog(name) for name in SUITES if args.suite in (name, "all")}
        elif args.fork:
            result = fork()
        else:
            batch = verify(args.verify) if args.verify else run(args.suite)
            if args.save:
                with args.save.open("xb") as output:
                    output.write(canonical(batch))
            result = summary(batch)
        print(canonical(result).decode())
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
