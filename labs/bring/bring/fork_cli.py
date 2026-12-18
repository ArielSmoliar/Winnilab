"""Run, fork and compare a local inventory scenario. No providers or live tools."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys

from winnilab import bundle
from winnilab.cli import _publish

from . import forking, runner
from .trial import select


def read(path):
    with Path(path).open("rb") as f:
        return bundle.decode(f.read(bundle.MAX_BYTES + 1))


def from_runner(case):
    """Adapt a Test Runner case to a single-order Fork Lab scenario."""
    runner.validate(case)
    tools = case["service"]["tools"]
    write, _ = select(tools, "debit", case.get("write"))
    lookup, _ = select(tools, "lookup", case.get("read"))
    fault = None
    if case["fault"] != "normal":
        fault = dict(kind=case["fault"], attempt=case["attempt"],
                     operation=write if case["fault"] == "lost_reply" else lookup)
    order = {k: case[k] for k in ("key", "item", "qty", "policy")}
    return dict(service=deepcopy(case["service"]), write=write, read=lookup, fault=fault,
                orders=[order], recording=None)


def _align(parent, child):
    """Keep the logical order even if a branch inserted or removed an operation."""
    left, right = ({op["id"]: op for op in report["operations"]} for report in (parent, child))
    keys = [o["key"] for o in parent["case"]["orders"]] + [None]
    kinds = ["send", "lookup", "decide", "retry", "finish", "summary"]

    def position(op_id):
        op = left.get(op_id) or right[op_id]
        return keys.index(op["key"]), kinds.index(op["kind"])

    rows = []
    for op_id in sorted(left.keys() | right.keys(), key=position):
        if op_id not in right:
            status = "parent_only"
        elif op_id not in left:
            status = "branch_only"
        elif bundle.canonical(left[op_id]) == bundle.canonical(right[op_id]):
            status = "same"
        else:
            status = "changed"
        rows.append(dict(id=op_id, status=status))
    return rows


def compare(parent, child, *, policies=None):
    """Require two replayable runs differing by at most one order policy."""
    left = forking.verify(parent, policies=policies)
    right = forking.verify(child, policies=policies)
    normalized = deepcopy(right["case"])
    changed = []
    for a, b in zip(left["case"]["orders"], normalized["orders"]):
        if a["policy"] != b["policy"]:
            changed.append(a["key"])
            b["policy"] = a["policy"]
    if len(changed) > 1 or bundle.canonical(normalized) != bundle.canonical(left["case"]):
        raise ValueError("Compare the same scenario with at most one changed order policy")
    # verify() above independently ran each case from the initial inventory.
    return dict(parent_digest=left["digest"], branch_digest=right["digest"],
                changed_order=changed[0] if changed else None,
                same_as_parent=left["digest"] == right["digest"],
                matches_fresh=bundle.canonical(child) == bundle.canonical(right),
                fresh_digest=right["digest"], alignment=_align(left, right))


def _summary(report):
    return {k: report[k] for k in ("verdict", "digest", "receipts", "state", "fired",
                                  "mismatches", "response", "ledger", "operations")}


def exhibit(case, name):
    """Prepare all verified checkpoint comparisons for an offline inspector."""
    parent = forking.run(case)
    checkpoints = []
    for key, snap in parent["checkpoints"].items():
        branches = []
        for policy in forking.POLICIES:
            child = forking.fork(parent, key, policy)
            evidence = compare(parent, child)
            branches.append(dict(policy=policy, branch=_summary(child), **evidence))
        service = {k: snap["service"][k] for k in ("state", "ledger", "attempts", "fired")}
        checkpoints.append(dict(id=key, agent=snap["agent"], service=service, branches=branches))
    return dict(name=name, case=parent["case"], parent=_summary(parent), checkpoints=checkpoints)


def _write(path, data):
    content = bundle.canonical(data)
    if len(content) > bundle.MAX_BYTES:
        raise ValueError("Output exceeds 16 MiB")
    _publish(path, content)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="winnilab-fork", description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action, help_text in (
        ("init", "write an editable starter or convert one Test Runner case"),
        ("run", "save a new scenario run and its checkpoints"),
        ("fork", "restore one saved checkpoint and change its pending policy"),
        ("compare", "verify two runs and align their operations"),
        ("verify", "reproduce every field and checkpoint"),
        ("check", "verify and exit according to the business outcome"),
    ):
        cmd = commands.add_parser(action, help=help_text)
        if action == "init":
            cmd.add_argument("--from-runner", type=Path, metavar="CASE")
        elif action == "run":
            cmd.add_argument("case", type=Path)
        else:
            cmd.add_argument("report", type=Path)
        if action == "compare":
            cmd.add_argument("child", type=Path)
        if action == "fork":
            cmd.add_argument("--at", required=True, help="saved checkpoint, e.g. kit-42:checked")
            cmd.add_argument("--policy", choices=forking.POLICIES, required=True)
        if action in ("init", "run", "fork", "compare"):
            cmd.add_argument("-o", "--output", type=Path, required=action != "compare",
                             help="new JSON file (existing files are never replaced)")
    args = parser.parse_args(argv)
    try:
        info = {}
        if args.action == "init":
            case = from_runner(read(args.from_runner) if args.from_runner else runner.example())
            forking.run(case)
            _write(args.output, case)
            return 0
        if args.action == "run":
            result = forking.run(read(args.case))
            _write(args.output, result)
        elif args.action == "fork":
            parent = read(args.report)
            result = forking.fork(parent, args.at, args.policy)
            info = compare(parent, result) | {"checkpoint": args.at}
            _write(args.output, result)
        elif args.action == "compare":
            info = compare(read(args.report), read(args.child))
            if args.output:
                _write(args.output, info)
            print(json.dumps(info, indent=2))
            return 0
        else:
            result = forking.verify(read(args.report))
        brief = {k: result[k] for k in ("verdict", "digest", "state", "receipts", "mismatches")}
        print(json.dumps(dict(**brief, checkpoints=list(result["checkpoints"]), **info), indent=2))
        if args.action == "check":
            return {"pass": 0, "fail": 1, "inconclusive": 3, "stopped": 4}[result["verdict"]]
        if args.action in ("run", "fork") and result["verdict"] == "stopped":
            return 4
        return 0
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Fork Lab error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
