"""Run a sweep, capture a counterexample and test one change against it."""
import argparse
from pathlib import Path
import sys

from winnilab import bundle
from winnilab.cli import _publish

from .experiment import AXES, compare, replay, search, sweep
from .simulation import DELAYS, POLICIES, TTLS


def _show(label, run):
    print(f"{label} · {run['service']} / {run['fault']} / {run['policy']} · "
          f"delay {run['delay']} ms · lifetime {run['ttl']} ms · {run['status']}")
    print(f"{run['reason']} Held {run['held']} · receipt {run['receipt'] or 'none'} · "
          f"{run['calls']} service calls · {run['elapsed']} ms")
    print("SHA-256", run["digest"])


def _summary(report):
    for policy in POLICIES:
        runs = [r for r in report["runs"] if r["policy"] == policy]
        passed = sum(r["status"] == "pass" for r in runs)
        calls = sum(r["calls"] for r in runs)
        elapsed = sum(r["elapsed"] for r in runs)
        print(f"{policy:10} {passed}/{len(runs)} passed · {calls} calls · "
              f"{elapsed / len(runs):.1f} ms mean virtual time")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="winnilab-studio", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="open a local experiment server")
    demo.add_argument("--port", type=int, default=0)
    grid = commands.add_parser("sweep", help="measure three policies on identical cases")
    find = commands.add_parser("find", help="reduce one failure from the selected grid")
    for cmd in (grid, find):
        for name, options in AXES.items():
            cmd.add_argument("--" + name, nargs="+", choices=options, type=type(options[0]),
                             default=list(options))
        cmd.add_argument("-o", "--output", type=Path)
    find.add_argument("--policy", choices=POLICIES, default="reconcile")
    for name, help_text in (("replay", "verify and inspect a saved case"),
                            ("check", "verify the baseline and require a passing outcome")):
        cmd = commands.add_parser(name, help=help_text)
        cmd.add_argument("file", type=Path)
        if name == "check":
            cmd.add_argument("--policy", choices=POLICIES)
            cmd.add_argument("--delay", type=int, choices=DELAYS)
            cmd.add_argument("--ttl", type=int, choices=TTLS)
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            if not 0 <= args.port <= 65535:
                parser.error("Choose a valid loopback port")
            from .server import serve
            serve(args.port)
        elif args.command in ("sweep", "find"):
            report = sweep(**{name: getattr(args, name) for name in AXES})
            _summary(report)
            if args.command == "find":
                pair = search(report, args.policy)
                if pair is None:
                    print(f"No {args.policy} failure in this workload.")
                    return 1
                probe, result = pair
                _show("Found", probe)
                _show("Reduced", result)
            else:
                result = report
            if args.output:
                _publish(args.output, bundle.canonical(result))
        else:
            baseline = replay(args.file)
            _show("Reproduced", baseline)
            if args.command == "replay":
                for event in baseline["events"]:
                    print(f"{event['at_ms']:4} ms  {event['operation']:20} {event['detail']}")
            else:
                trial = compare(baseline, policy=args.policy, delay=args.delay, ttl=args.ttl)
                _show("Checked", trial)
                return int(trial["status"] != "pass")
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Studio stopped. {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
