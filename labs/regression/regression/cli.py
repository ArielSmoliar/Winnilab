"""Reproduce a refund incident and test a retry handler offline."""
import argparse
from pathlib import Path
import sys

from winnilab import bundle
from winnilab.cli import _publish

from .gate import check, read_case, replay, reproduce
from .handlers import HANDLERS


def summary(result):
    count = len(result["ledger"])
    total = sum(row["amount_cents"] for row in result["ledger"])
    return (f'{result["status"].upper()} · receipt {result["receipt"] or "missing"} '
            f'at {result["returned_ms"]} ms · {count} refund(s) · {total} cents · '
            f'{result["calls"]} call(s)')


def main(argv=None):
    parser = argparse.ArgumentParser(prog="winnilab-regression", description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name, title in (
        ("capture", "compare a built-in baseline with independent observations and save it"),
        ("replay", "verify an entire archived example, including event descriptions"),
        ("check", "evaluate a handler against clean inputs or a verified archive"),
    ):
        command = sub.add_parser(name, help=title)
        command.add_argument("file", type=Path)
        if name == "capture":
            command.add_argument("--observed", required=True, type=Path)
            command.add_argument("-o", "--output", required=True, type=Path)
            command.add_argument("--handler", choices=HANDLERS, default="original")
        if name == "check":
            command.add_argument("--handler", choices=HANDLERS, required=True)
        if name == "replay":
            command.add_argument("--extract", type=Path, help="write only the verified inputs for CI")
        command.add_argument("--json", action="store_true", help="print the result as JSON")
    args = parser.parse_args(argv)
    try:
        data = bundle._read(args.file)
        if args.action == "capture":
            result = reproduce(data, HANDLERS[args.handler], bundle._read(args.observed))
            saved = {"case": data, "handler": args.handler, "result": result}
            replay(saved)
            _publish(args.output, bundle.canonical(saved))
        elif args.action == "replay":
            result = replay(data)
            if args.extract:
                _publish(args.extract, bundle.canonical(data["case"]))
        else:
            result = check(read_case(data), HANDLERS[args.handler])
        if args.json:
            print(bundle.canonical(result).decode())
        else:
            label = {"capture": "Evidence matched", "replay": "Replay matched",
                     "check": f"Checked {getattr(args, 'handler', '')}"}[args.action]
            print(label, "·", summary(result))
            print(result["reason"])
            if args.action == "replay":
                for event in result["events"]:
                    print(f'{event["at_ms"]:6} ms  {event["kind"]:9} {event["detail"]}')
        return int(args.action == "check" and result["status"] != "pass")
    except (ValueError, OSError) as exc:
        print(f"Regression stopped. {exc}", file=sys.stderr)
        return 2
