"""Freeze, run and verify two local help-desk controls."""
import argparse
import json
from pathlib import Path

from winnilab.bundle import canonical
from labs.benchmark.pilot.batch import save

from .. import pilot
from . import freeze, run, verify


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("freeze")
    prepare.add_argument("manifest", type=Path)
    prepare.add_argument("--repeats", type=int, default=1)
    execute = commands.add_parser("run")
    execute.add_argument("manifest", type=Path)
    execute.add_argument("commitment")
    execute.add_argument("evidence", type=Path)
    audit = commands.add_parser("verify")
    audit.add_argument("evidence", type=Path)
    audit.add_argument("receipt")
    args = parser.parse_args(argv)
    try:
        if args.command == "freeze":
            manifest = freeze(repeats=args.repeats)
            save(args.manifest, canonical(manifest))
            print(manifest["commitment"])
        elif args.command == "run":
            manifest = pilot.read(args.manifest)
            if not isinstance(manifest, dict) or manifest.get("commitment") != args.commitment:
                parser.error("expected the original manifest commitment")
            evidence = run(manifest)
            save(args.evidence, canonical(evidence))
            print(pilot.digest(evidence))
        else:
            evidence = pilot.read(args.evidence)
            if pilot.digest(evidence) != args.receipt:
                parser.error("expected the original study receipt")
            print(json.dumps(verify(evidence), indent=2, sort_keys=True))
    except FileExistsError:
        parser.error("choose a new output file")
    except (OSError, ValueError):
        parser.error("could not read, reproduce or save matched controls")


if __name__ == "__main__":
    main()
