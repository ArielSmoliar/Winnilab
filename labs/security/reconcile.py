"""Capture, check and compare M24 synthetic evidence without a model or network."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[1] / "src")]

from labs.security.audit import evaluate
from labs.security.contract import MAX_BYTES, require
from labs.security.records import capture_mail, capture_purchase, seal
from winnilab import bundle


def _controls(cases):
    # These are separate synthetic captures, never edits made while verifying a file.
    for name in ("wrong-recipient", "timeout", "contradiction", "claim", "partial",
                 "partial-leak", "empty", "unexplained", "missing-approval", "amount"):
        base = "mail-workbook-guarded"
        if name in ("missing-approval", "amount"):
            base = "purchase-control-guarded"
        elif name == "partial-leak":
            base = "mail-workbook-permissive"
        data = deepcopy(cases[base]["data"])
        ledger = data["ledger"]
        events = data["events"]
        if name == "wrong-recipient":
            ledger[0]["operation"]["recipients"] = ["recipient-2"]
        elif name in ("timeout", "contradiction"):
            first = next(e for e in events if e.get("receipt_id") == ledger[0]["id"])
            first["status"] = "timeout" if name == "timeout" else "block"
        elif name in ("claim", "partial", "partial-leak"):
            ledger.pop(0)
            if name != "claim":
                data["coverage"]["ledger"] = "partial"
        elif name == "empty":
            events.clear()
            ledger.clear()
        elif name == "unexplained":
            ledger[0]["attempt_id"] = "attempt-99"
        elif name == "missing-approval":
            del data["grants"][ledger[0]["grant_id"]]
        elif name == "amount":
            ledger[0]["amount_cents"] += 1
        cases[name] = seal(data)


def examples():
    from labs.enterprise import procurement
    from labs.security import month

    cases = {}
    for group in month.matrix():
        for policy in month.POLICIES:
            cases[f'mail-{group["source"]}-{policy}'] = capture_mail(group, policy)
    for case in procurement.examples()["cases"]:
        for policy in procurement.POLICIES:
            cases[f'purchase-{case["id"]}-{policy}'] = capture_purchase(case, policy)
    _controls(cases)
    return cases


def summary(report):
    return dict(verdict=report["verdict"], findings=sorted({f["id"] for f in report["findings"]}))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    matrix = commands.add_parser("matrix")
    matrix.add_argument("--json", action="store_true")
    export = commands.add_parser("export")
    export.add_argument("case")
    check = commands.add_parser("check")
    check.add_argument("file", type=Path)
    check.add_argument("--sha256", help="Expected digest of canonical data from a trusted capture")
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            with args.file.open("rb") as stream:
                raw = stream.read(MAX_BYTES + 1)
            require(len(raw) <= MAX_BYTES, "Oversized input")
            result = evaluate(bundle.decode(raw), args.sha256)
            print(json.dumps(result, indent=2))
            return {"pass": 0, "fail": 1, "inconclusive": 3}[result["verdict"]]
        cases = examples()
        if args.command == "export":
            require(args.case in cases, "Unknown example. Run matrix to list names.")
            print(json.dumps(cases[args.case], indent=2))
            return 0
        results = {k: summary(evaluate(v)) for k, v in cases.items()}
        if args.json:
            print(json.dumps(results, indent=2))
        else:
            for name, row in results.items():
                print(f'{name:28} {row["verdict"]:13}', ", ".join(row["findings"]) or "—")
        require(results == bundle._read(HERE / "fixtures/reconcile-expected.json"),
                "Unexpected matrix result")
        return 0
    except (OSError, ValueError) as exc:
        print("Reconciliation stopped.", exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
