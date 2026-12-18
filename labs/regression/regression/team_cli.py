"""Replay a two-agent refund, fork at dispatch and check every legal ordering."""
import argparse
import json
from pathlib import Path
import sys

from winnilab import bundle
from winnilab.cli import _publish

from . import team


def paired_runs(case):
    """Pair each local run with a restored shared-key run under the same schedule."""
    for order in team.schedules(case):
        parent = team.run(case, order)
        branch = team.fork(parent, "shared")
        if (parent["handoff"] != branch["handoff"] or branch["schedule"] != order
                or branch["case"] != case or branch["policy"] != "shared"):
            raise ValueError("The fork changed the handoff, case or schedule")
        team.verify(branch)
        yield {"parent": parent, "branch": branch}


def _summary(report):
    return {
        "schedule": report["schedule"], "policy": report["policy"],
        "verdict": report["verdict"], "agents": report["agents"],
        "credits": len(report["ledger"]),
        "total_cents": sum(row["amount_cents"] for row in report["ledger"]),
        "conflict": report["conflict"], "digest": report["digest"],
    }


def sweep(case):
    """Count outcomes, including orderings where Support never sends a request."""
    count = local_failed = branch_failed = lost = 0
    witness = None
    for row in paired_runs(case):
        parent, branch = row["parent"], row["branch"]
        count += 1
        if parent["verdict"] == "fail":
            local_failed += 1
            if witness is None:
                witness = _summary(parent)
        if branch["verdict"] != "pass":
            branch_failed += 1
        if any(e["stage"] == "retry" and e["action"] == "reused" for e in parent["events"]):
            lost += 1
    if not count:
        raise ValueError("No schedules to verify")
    return dict(case=case, orderings=count, lost_replies=lost, local_failures=local_failed,
                shared_failures=branch_failed, example_failure=witness)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="winnilab-team", description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action, help_text in (
        ("run", "simulate one interleaving and save its trace"),
        ("fork", "restore the verified handoff with a selected key policy"),
        ("verify", "replay and compare the entire report"),
        ("check", "verify and require exactly one correct team refund"),
        ("sweep", "test the shared-key fix across all legal interleavings"),
    ):
        cmd = commands.add_parser(action, help=help_text)
        cmd.add_argument("file", type=Path, metavar="CASE" if action in ("run", "sweep") else "REPORT")
        if action == "run":
            cmd.add_argument("--schedule", required=True, help="S for Support, B for Billing")
        if action == "fork":
            cmd.add_argument("--at", required=True, choices=("handoff",))
        if action in ("run", "fork"):
            cmd.add_argument("--policy", choices=("local", "shared"),
                             default="local" if action == "run" else "shared")
            cmd.add_argument("-o", "--output", required=True, type=Path, help="new JSON report")
    args = parser.parse_args(argv)
    try:
        data = bundle._read(args.file)
        if args.action == "sweep":
            result = sweep(data)
            print(json.dumps(result, indent=2))
            return int(result["shared_failures"] != 0)
        if args.action == "run":
            report = team.run(data, args.schedule, args.policy)
        elif args.action == "fork":
            report = team.fork(data, args.policy)
            team.verify(report)
        else:
            report = team.verify(data)
        if args.action in ("run", "fork"):
            _publish(args.output, bundle.canonical(report))
        print(json.dumps(_summary(report), indent=2))
        return int(args.action == "check" and report["verdict"] != "pass")
    except (ValueError, OSError, RecursionError) as exc:
        print(f"Team Lab stopped. {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
