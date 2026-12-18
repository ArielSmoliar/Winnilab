"""Match a sanitized OTLP JSON refund trace to local service credits."""
import argparse
from pathlib import Path
import sys

from winnilab import bundle
from winnilab.cli import _publish

from .handoff import build
from .incident import read, reconstruct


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


def main(argv=None):
    parser = argparse.ArgumentParser(prog="winnilab-incident", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, desc in (
        ("analyze", "emit a minimized reconstruction as JSON"),
        ("check", "exit 0 for single, 1 for duplicate, 2 for invalid or 3 for inconclusive"),
        ("verify", "compare a report with a fresh analysis of its source records"),
        ("handoff", "reproduce an eligible duplicate in Evidence Lab"),
    ):
        cmd = commands.add_parser(name, help=desc)
        if name == "verify":
            cmd.add_argument("report", type=Path)
        cmd.add_argument("trace", type=Path, help="sanitized OTLP JSON")
        cmd.add_argument("ledger", type=Path, nargs="?", help="service JSON for the same operation")
        if name in ("analyze", "handoff"):
            cmd.add_argument("-o", "--output", type=Path, required=name == "handoff",
                             help="write to a new file")
    args = parser.parse_args(argv)
    try:
        report = reconstruct(read(args.trace), read(args.ledger) if args.ledger else None)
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
