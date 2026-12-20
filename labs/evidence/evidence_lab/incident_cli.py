"""Match sanitized local traces to independent service records."""
import argparse
from pathlib import Path
import sys

from winnilab import bundle
from winnilab.cli import _publish

from . import feedback, providers, studio_replay
from .handoff import build
from .incident import read, reconstruct
from .studio import import_incident


def to_evidence(report):
    """Translate a newly reconstructed, exact retry-first duplicate into M8."""
    if report["verdict"] != "duplicate":
        raise ValueError("A verified duplicate is required for an Evidence Lab handoff")
    first, retry = report["attempts"]
    early, late = report["commits"]
    timeout = first["end_ms"]
    if (early["attempt"] != 2 or late["attempt"] != 1 or timeout <= 10
            or retry["start_ms"] != timeout or retry["end_ms"] != timeout + 10
            or early["at_ms"] != retry["end_ms"] or late["at_ms"] <= early["at_ms"]):
        raise ValueError("Evidence Lab requires a timeout above 10 ms, an immediate "
                         "10 ms retry posted at return, then a later original credit")
    # Names and service identifiers must never cross the handoff boundary.
    caller = dict(id="refund-1", amount_cents=report["amount_cents"], timeout_ms=timeout,
                  returned_ms=retry["end_ms"], receipt=retry["receipt"])
    ledger = dict(id=caller["id"],
                  retry=dict(at_ms=early["at_ms"], amount_cents=early["amount_cents"],
                             receipt=early["receipt"]),
                  original=dict(earliest_ms=late["at_ms"], latest_ms=late["at_ms"],
                                amount_cents=late["amount_cents"], receipt=late["receipt"]))
    result = build(caller, ledger, {"ttl_ms": 150, "deadline_ms": max(400, timeout + 1)})
    if result["report"]["matched"] != 1:
        raise ValueError("The simulated service did not reproduce this evidence")
    return result


class _IncidentParser(argparse.ArgumentParser):
    def error(self, message):
        # argparse normally includes rejected paths and unknown flags verbatim.
        self.print_usage(sys.stderr)
        self.exit(2, "Invalid incident arguments. See winnilab-incident --help.\n")


def main(argv=None):
    parser = _IncidentParser(prog="winnilab-incident", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, desc in (
        ("feedback", "verify and write offline JSON and JUnit to a new directory"),
        ("fork", "display the Studio timeline and export a first-write-wins repair"),
        ("replay", "check a Studio fork against local source evidence"),
        ("import", "import a Studio incident from local trace and service evidence"),
        ("analyze", "emit a minimized reconstruction as JSON"),
        ("check", "exit 0 for single, 1 for duplicate, 2 for invalid or 3 for inconclusive"),
        ("verify", "compare a report with a fresh analysis of its source records"),
        ("handoff", "reproduce an eligible duplicate in Evidence Lab"),
    ):
        cmd = commands.add_parser(name, help=desc)
        if name in ("verify", "replay", "feedback"):
            cmd.add_argument("report", type=Path)
        if name in ("fork", "replay", "feedback"):
            cmd.add_argument("--operation", default="operation-1", help="imported operation alias")
            cmd.add_argument("--after", help="last inherited event ID (default first timeout or send-1)")
        if name in ("replay", "feedback"):
            cmd.add_argument("--branch", choices=feedback.BRANCHES, default="repair")
        if name == "feedback":
            cmd.add_argument("--out-dir", required=True, type=Path)
        if name in ("import", "fork", "replay", "feedback"):
            source = cmd.add_mutually_exclusive_group()
            source.add_argument("--m13", action="store_true", help="read the M13 refund profile")
            source.add_argument("--provider", choices=tuple(providers.FORMATS),
                                help="read a versioned, sanitized provider export")
        cmd.add_argument("trace", type=Path, help="sanitized trace JSON")
        cmd.add_argument("ledger", type=Path, nargs="?", help="service JSON for the same application")
        if name in ("import", "analyze", "handoff", "fork"):
            cmd.add_argument("-o", "--output", type=Path, required=name == "handoff",
                             help="write to a new file")
    args = parser.parse_args(argv)
    try:
        if args.command in ("fork", "replay", "feedback"):
            options = dict(m13=args.m13, provider=args.provider,
                           operation=args.operation, after=args.after)
            if args.command == "feedback":
                row = feedback.export(args.out_dir, args.report, args.trace, args.ledger,
                                      branch=args.branch, **options)
                print(bundle.canonical(row).decode())
                return row["exit_code"]
            trace, ledger = read(args.trace), read(args.ledger) if args.ledger else None
            if args.command == "fork":
                result = studio_replay.regression(trace, ledger, **options)
                if args.output:
                    _publish(args.output, bundle.canonical(result))
                print(*studio_replay.walkthrough(result), sep="\n")
                return 0
            result = studio_replay.verify(read(args.report), trace, ledger, **options)
            code = studio_replay.status(result, args.branch)
            print("Replay", result["fidelity"], args.branch,
                  {0: "pass", 1: "fail", 3: "inconclusive"}[code])
            return code
        trace, ledger = read(args.trace), read(args.ledger) if args.ledger else None
        if args.command == "import":
            report = import_incident(trace, ledger, m13=args.m13, provider=args.provider)
        else:
            report = reconstruct(trace, ledger)
        if args.command == "verify":
            saved = read(args.report)
            # Canonical bytes distinguish booleans from integers. Never print
            # a diff of the untrusted report, even on malformed input.
            if bundle.canonical(saved) != bundle.canonical(report):
                raise ValueError("Report differs from the reconstruction")
            print("Verified against the supplied evidence.")
        elif args.command == "check":
            print(report["verdict"])
            for issue in report["issues"]:
                print(issue)
            return {"single": 0, "duplicate": 1, "inconclusive": 3}[report["verdict"]]
        else:
            data = to_evidence(report) if args.command == "handoff" else report
            payload = bundle.canonical(data)
            if args.output:
                _publish(args.output, payload)
            else:
                print(payload.decode())
        return 0
    except (OSError, bundle.ContractError):
        print("Cannot write a new file or validate the report. Check the format and "
              "choose an unused output path.", file=sys.stderr)
    except ValueError as exc:
        # The importer uses fixed messages without filenames or source values.
        print(f"Incident error: {exc}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
