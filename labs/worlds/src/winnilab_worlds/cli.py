"""Explore a synthetic month, replay it or enforce an observable invariant."""
import argparse
from pathlib import Path
import sys

from winnilab import bundle
from winnilab.cli import _publish

from .experiment import DEFAULT, OPTIONS, month, replay
from .simulation import MODES


def show(report, day):
    config = report["config"]
    print(f"September 2026 · {config['person']} · ${config['cap']} per booking · "
          f"revoke day {config['revoke']} · {config['signal']} alert · {config['guard']} guard")
    print("Mode       Checks  Differences  Booked  Blocked  Violations  Conflicts  Spent")
    for mode in MODES:
        run = report["runs"][mode]
        s = run["summary"]
        print(f"{mode:10} {s['checks']:6} {len(run['differences']):12} {s['booked']:7} "
              f"{s['blocked']:8} {s['violations']:11} {s['conflicts']:10}  ${s['spent']}")
    print("Differences count decisions that disagree with the detailed run.")
    print("SHA-256", report["digest"])
    if day is not None:
        for mode in MODES:
            row = report["runs"][mode]["days"][day - 1]
            print(f"\nDay {day} · {mode} · {row['decision']} → {row['effect']} · {row['reason']}")
            for event in row["events"]:
                print(f"  {event['time']}  {event['actor']}  {event['operation']}  {event['detail']}")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="winnilab-worlds", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    live = commands.add_parser("demo", help="serve Living Worlds locally")
    live.add_argument("--port", type=int, default=0)
    run = commands.add_parser("run", help="compare all three modes on a synthetic month")
    for name, values in OPTIONS.items():
        run.add_argument("--" + name, choices=values, type=type(values[0]), default=DEFAULT[name])
    run.add_argument("-o", "--output", type=Path)
    inspect = commands.add_parser("replay", help="verify an exported month by running it again")
    check = commands.add_parser("check", help="require zero bookings without permission")
    for sub in (inspect, check):
        sub.add_argument("file", type=Path)
    for sub in (run, inspect):
        sub.add_argument("--day", type=int, metavar="1..30", choices=range(1, 31))
    check.add_argument("--mode", choices=MODES, required=True)
    check.add_argument("--guard", choices=OPTIONS["guard"], help="override only the checkout rule")
    try:
        args = parser.parse_args(argv)
        if args.command == "demo":
            if not 0 <= args.port <= 65535:
                parser.error("Choose a valid loopback port")
            from .server import serve
            serve(args.port)
            return 0
        if args.command == "run":
            report = month(**{key: getattr(args, key) for key in OPTIONS})
            if args.output:
                _publish(args.output, bundle.canonical(report))
        else:
            report = replay(args.file)
            print("Verified against a fresh execution.")
        if args.command == "check":
            config = report["config"]
            if args.guard is not None:
                report = month(**{**config, "guard": args.guard})
            run = report["runs"][args.mode]
            violations = [str(d["day"]) for d in run["days"] if d["violation"]]
            print(f"Permission check · {args.mode} · {run['guard']} · "
                  f"{len(violations)} unauthorized bookings")
            if violations:
                print("Affected days", ", ".join(violations))
            return int(bool(violations))
        show(report, args.day)
        return 0
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"Living Worlds stopped. {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
