"""Local reviewer commands. Only the replay summary is an aggregate export."""
import argparse
import json
import os
from pathlib import Path
import sys

from winnilab.bundle import canonical, decode

from ..calibration import require
from ..shadow.private.__main__ import offline
from . import demo, example, generate, receipt, replay, review, verify


def save(path, bundle):
    with open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as output:
        output.write(canonical(bundle) + b"\n")
    print(receipt(bundle))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo").add_argument("--save", type=Path)
    for name in ("generate", "inspect", "review", "replay"):
        cmd = commands.add_parser(name)
        cmd.add_argument("folder", type=Path)
        cmd.add_argument("events", type=Path)
        if name != "generate":
            cmd.add_argument("bundle", type=Path)
            cmd.add_argument("receipt")
        if name == "generate":
            cmd.add_argument("--seed", type=int, default=42)
        if name in ("generate", "review"):
            cmd.add_argument("output", type=Path)
        if name == "review":
            cmd.add_argument("id")
            cmd.add_argument("decision", choices=["approve", "reject", "edit"])
            cmd.add_argument("reviewer")
            edits = cmd.add_mutually_exclusive_group()
            edits.add_argument("--replays", type=int)
            edits.add_argument("--fault", choices=["timeout", "unavailable", "stale"])
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            history, bundle, token = demo()
            summary = replay(history, bundle, token)
            if args.save is None:
                print(json.dumps(summary))
            else:
                args.save.mkdir(mode=0o700)
                (args.save / "coverage.json").write_bytes(canonical(summary) + b"\n")
                save(args.save / "bundle.json", bundle)
            return 0
        history = example(args.folder, args.events)
        if args.command == "generate":
            save(args.output, generate(history, seed=args.seed))
            return 0
        require(args.bundle.is_file() and not args.bundle.is_symlink())
        with args.bundle.open("rb") as f:
            bundle = decode(f.read((16 << 20) + 1))
        if args.command == "replay":
            print(json.dumps(replay(history, bundle, args.receipt)))
            return 0
        decisions = verify(history, bundle, args.receipt)
        if args.command == "inspect":
            for case in bundle["cases"]:
                visible = {k: v for k, v in case.items() if k not in ("source", "manifest")}
                print(json.dumps(dict(visible, latest=decisions.get(case["id"]))))
        else:
            edit = None if args.replays is None else {"replays": args.replays}
            if args.fault is not None:
                edit = {"fault": args.fault}
            save(args.output, review(bundle, args.id, args.decision, args.reviewer, edit=edit))
        return 0
    except (OSError, TypeError, ValueError, KeyError, OverflowError, RecursionError):
        print("Rejected. Check synthetic history, training split, evidence, receipt, "
              "review fields and fresh output path.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.addaudithook(offline)
    raise SystemExit(main())
