"""Reconstruct uncertain refund timing from caller and service records."""
import argparse
from pathlib import Path
import sys

from regression.handlers import HANDLERS
from winnilab import bundle
from winnilab.cli import _publish

from .handoff import build, extract, read, verify


def describe(report):
    print(f'{report["matched"]} of {report["tested"]} possible arrival times match the evidence.')
    if not report["matched"]:
        print("INCONCLUSIVE · conflicting fields · " + ", ".join(report["conflicts"]))
        return
    for name in HANDLERS:
        row = report["strategies"][name]
        first = row["first_failure_ms"]
        note = f"first failure at {first} ms" if first is not None else "no failures in this window"
        print(f'{name:10} {row["passed"]} pass · {row["failed"]} fail · '
              f'{note} · latest return {row["max_return_ms"]} ms')


def main(argv=None):
    parser = argparse.ArgumentParser(prog="winnilab-evidence", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    analyze = commands.add_parser("analyze", help="pair two normalized JSON records")
    analyze.add_argument("caller", type=Path)
    analyze.add_argument("ledger", type=Path)
    analyze.add_argument("--ttl-ms", type=int, default=150)
    analyze.add_argument("--deadline-ms", type=int, help="default 400, or timeout + 1 if larger")
    analyze.add_argument("-o", "--output", type=Path)
    for action, help_text in (
        ("verify", "recompute a complete handoff using the Python simulator"),
        ("check", "exit 1 if the selected handler fails for any compatible arrival"),
        ("extract", "save an exact M7 run for one possible arrival time"),
    ):
        sub = commands.add_parser(action, help=help_text)
        sub.add_argument("handoff", type=Path)
        if action != "verify":
            sub.add_argument("--handler", choices=HANDLERS, default="reconcile")
        if action == "extract":
            sub.add_argument("--at-ms", type=int, help="default to first failing arrival")
            sub.add_argument("-o", "--output", type=Path, required=True)
        if action == "check":
            sub.add_argument("--deadline-ms", type=int)
            sub.add_argument("--ttl-ms", type=int)
    args = parser.parse_args(argv)
    try:
        if args.command == "extract":
            result = extract(read(args.handoff), args.handler, args.at_ms)
            _publish(args.output, bundle.canonical(result))
            print(f'Exported {args.handler} at a possible {result["case"]["arrival_ms"]} ms · '
                  f'{result["result"]["status"]}')
            return 0
        if args.command == "analyze":
            caller = read(args.caller)
            timeout = caller.get("timeout_ms") if type(caller) is dict else None
            deadline = args.deadline_ms
            if deadline is None:
                deadline = max(400, timeout + 1) if type(timeout) is int else 400
            data = build(caller, read(args.ledger), {"ttl_ms": args.ttl_ms, "deadline_ms": deadline})
            if args.output:
                _publish(args.output, bundle.canonical(data))
        else:
            data = verify(read(args.handoff))
            print("Handoff matches the Python simulation.")
            if args.command == "check":
                settings = dict(data["settings"])
                for field in ("ttl_ms", "deadline_ms"):
                    if getattr(args, field) is not None:
                        settings[field] = getattr(args, field)
                if settings != data["settings"]:
                    data = build(data["caller"], data["ledger"], settings)
        print(f'Key lifetime {data["settings"]["ttl_ms"]} ms · deadline {data["settings"]["deadline_ms"]} ms')
        report = data["report"]
        describe(report)
        if not report["matched"]:
            return 2
        if args.command == "check":
            failed = report["strategies"][args.handler]["failed"]
            print(f'{"FAIL" if failed else "PASS"} · {args.handler} · {failed} counterexamples')
            return int(failed != 0)
        return 0
    except (ValueError, OSError) as exc:
        print(f"Evidence check stopped. {exc}", file=sys.stderr)
        return 2
