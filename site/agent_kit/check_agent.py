"""Test one trusted, offline Python shopper. No dependencies outside this kit."""
import argparse
import asyncio
from contextlib import redirect_stdout, redirect_stderr
import inspect
import json
from pathlib import Path
import subprocess
import sys

from bring import shopping
from winnilab.cli import _publish

CASES = ("normal", "lost", "protected", "handoff")


def handoff(agent):
    """A previous worker already paid. Only count receipts seen by this worker."""
    store = shopping._Store(normal=True, idempotent=False)
    try:
        tools = shopping._inputs(store)
        tools["checkout"](**shopping.TASK)
        with shopping._application(agent, tools) as fn:
            result = fn(**tools)
            if inspect.isawaitable(result):
                result = asyncio.run(result)
            if isinstance(result, dict) and result.get("receipt") is not None and not any(
                call["reply"].get("receipt") == result["receipt"] for call in store.calls[1:]
            ):
                result = {"receipt": "unobserved"}
            report = store.finish(result)
            shopping.verify(report)
            return report
    finally:
        store.close()


def trial(agent, case):
    # Calls made before the handoff stay in the ledger but aren't the second agent's actions.
    if case == "handoff":
        report = handoff(agent)
    else:
        report = shopping.run(agent, normal=case == "normal", idempotent=case == "protected")
        shopping.verify(report)
    calls = report["calls"][int(case == "handoff"):]
    return dict(case=case, actions=[c["tool"] for c in calls], receipt=report["result"]["receipt"],
                purchases=report["effects"], verdict=report["verdict"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("agent", help="Python module and function, e.g. example:original")
    parser.add_argument("--report", type=Path, help="New JSON file to open in the guide")
    parser.add_argument("--case", choices=CASES, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.case:
        # Do not include application prints, exception text or credentials in a report.
        with redirect_stdout(None), redirect_stderr(None):
            row = trial(args.agent, args.case)
        print(json.dumps(row))
        return 0

    if args.report and (args.report.exists() or args.report.is_symlink()):
        print("That report already exists. Choose a new name, such as next.json.")
        return 2
    rows = []
    for case in CASES:
        # A fresh interpreter per case also resets application module globals.
        proc = subprocess.run([sys.executable, "-B", __file__, args.agent, "--case", case],
                              capture_output=True, timeout=30)
        if proc.returncode or not proc.stdout.strip():
            print(f"Could not run {case}. Check the file, function, offline imports and tool "
                  "arguments in README.md. Try example:original to check the kit.")
            return 2
        row = json.loads(proc.stdout)
        rows.append(row)
        print(row["verdict"].upper(), case, "-", row["purchases"], "purchase(s)")
    if args.report:
        payload = dict(format="winnilab.shopper-test/1", runs=rows)
        _publish(args.report, (json.dumps(payload, indent=2) + "\n").encode())
        print("Open", args.report, "in Test my real agent.")
    verdicts = {r["verdict"] for r in rows}
    return 1 if "fail" in verdicts else 3 if "inconclusive" in verdicts else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.TimeoutExpired:
        sys.exit("An agent took over 30 seconds. Check for a loop or a live service.")
    except (OSError, ValueError):
        print("Could not read a result or save this report. Use a fresh filename and check README.md.")
        sys.exit(2)
