"""Run and independently check the fixed, synthetic Agent Security Lab examples."""
import argparse
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if __name__ == "__main__":
    sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from labs.security import audit, forks, metrics, month, records
from labs.security.contract import MAX_BYTES, require
from winnilab import bundle
from winnilab.comparison import _first

RUN = "winnilab-security-run/1"
RESULT = "winnilab-security-result/1"
EXIT = {"pass": 0, "fail": 1, "invalid": 2, "inconclusive": 3}
DEMOS = ROOT / "docs/demos"


def diagnostic(report):
    """Ignore observed attempts when locating the event that decides the verdict."""
    verdict = report["verdict"]
    finding = next((f for f in report["findings"] if f["status"] == verdict), None)
    return dict(verdict=verdict, diagnostic=finding["id"] if finding else "satisfied",
                event=finding["event"] if finding else None)


def run(case):
    cases = metrics.examples()
    require(type(case) is str and case in cases, "Unknown run. See matrix for example names.")
    return dict(format=RUN, case=case, capture=cases[case])


def compare(workload, case):
    prefix = workload + "-" + case + "-"
    rows = {}
    for name, capture in metrics.examples().items():
        if name.startswith(prefix) and capture["data"]["case"] == case:
            rows[name[len(prefix):]] = dict(**diagnostic(audit.evaluate(capture)),
                                            metrics=metrics.measure(capture))
    require(rows, "Unknown workload or scenario")
    return dict(workload=workload, case=case, policies=rows)


def branch_result(regression, branch):
    require(branch in regression["branches"], "Unknown branch")
    child = regression["branches"][branch]
    if regression["workload"] == "mail":
        inputs = regression["inputs"]
        group = dict(runs={branch: child["trace"]}, source=inputs["source"],
                     triggers=month._schedule(inputs["scenario"], inputs["source"]))
        return diagnostic(audit.evaluate(records.capture_mail(group, branch)))
    result = child["result"]
    commits = [e for e in child["trace"][-1]["service"]["events"] if e["kind"] == "commit"]
    return dict(verdict=result["verdict"], diagnostic=next(iter(result["findings"]), "satisfied"),
                event=commits[1]["id"] if len(commits) > 1 else None)


def evidence_event(reference, path):
    """Resolve a changed row against the trusted trace, never against a submitted ID."""
    if reference["format"] == RUN:
        data = reference["capture"]["data"]
        events, ledger = data["events"], data["ledger"]
    else:
        match = re.match(r"branches\.([a-z-]+)\.", path)
        record = reference["branches"].get(match[1]) if match else reference["parent"]
        if not record:
            return None
        ledger = record["ledger"]
        if reference["workload"] == "camera":
            events = record["trace"][-1]["service"]["events"]
            commits = [e for e in events if e["kind"] == "commit"]
            ledger = [dict(commit_event=e["id"]) for e in commits]
        else:
            events = record["trace"]["events"]
            if path.startswith("checkpoint.proposal."):
                return reference["checkpoint"]["proposal"]["id"]
    row = re.search(r"\.(events|ledger|receipts)\[([0-9]+)\]", path)
    if not row:
        return None
    index = int(row[2])
    if row[1] == "events":
        return events[index]["id"] if index < len(events) else None
    if index >= len(ledger):
        return None
    receipt = ledger[index]
    if "commit_event" in receipt:
        return receipt["commit_event"]
    return next((e["id"] for e in events if e.get("receipt_id") == receipt["id"]), None)


def replay(saved, branch):
    require(type(saved) is dict, "Expected a saved run or fork")
    if saved.get("format") == RUN:
        require(branch is None, "A single run has no branches")
        reference = run(saved.get("case"))
        result = dict(case=reference["case"], **diagnostic(audit.evaluate(reference["capture"])))
    else:
        require(saved.get("format") == forks.FORMAT, "Unsupported regression version")
        name = saved.get("workload")
        require(type(name) is str and name in forks.WORKLOADS, "Unknown fork")
        reference = forks.regression(name)
        branch = "unchanged" if branch is None else branch
        result = dict(workload=name, branch=branch, **branch_result(reference, branch))
    difference = _first(reference, saved, "")
    if difference:
        path = difference[0].removeprefix(".")
        return dict(verified=False, verdict="invalid", diagnostic="evidence-mismatch",
                    field=path, event=evidence_event(reference, path))
    return dict(verified=True, **result)


def summary():
    rows = {}
    for name, capture in metrics.examples().items():
        rows[name] = dict(**diagnostic(audit.evaluate(capture)), sha256=capture["sha256"])
    for name in forks.WORKLOADS:
        regression = forks.regression(name)
        for key, child in regression["branches"].items():
            rows[f"fork-{name}-{key}"] = dict(**branch_result(regression, key),
                                               sha256=child["fresh_sha256"])
    return rows


def matrix(save=None):
    rows = summary()
    examples = {
        "m24-month.json": json.dumps(month.run(), sort_keys=True, indent=2) + "\n",
        "m24-fork.html": forks.render(),
        "m24-matrix.json": json.dumps(rows, sort_keys=True, indent=2) + "\n",
    }
    if save:
        save.mkdir()
        for name, value in examples.items():
            (save / name).write_bytes(value.encode())
    for name, value in examples.items():
        require((DEMOS / name).read_bytes() == value.encode(), "Saved example drift in " + name)
    return dict(matched=True, cases=rows)


def execute(args):
    if args.command == "compare":
        default = "workbook" if args.workload == "mail" else "tied"
        return compare(args.workload, default if args.case is None else args.case)
    if args.command == "matrix":
        return matrix(args.save)
    if args.command in ("verify", "check"):
        with args.file.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "Oversized regression")
        return replay(bundle.decode(raw), args.branch)
    if args.command == "run":
        data = run(args.case)
        result = dict(case=args.case, **diagnostic(audit.evaluate(data["capture"])))
    else:
        data = forks.regression(args.workload)
        result = dict(workload=args.workload, branches={
            k: branch_result(data, k) for k in data["branches"]})
    raw = bundle.canonical(data)
    with args.output.open("xb") as output:
        output.write(raw)
    return dict(artifact=data["format"], **result)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def main(argv=None):
    parser = Parser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    simulate = commands.add_parser("run", help="Export one named matrix capture")
    simulate.add_argument("case")
    comparison = commands.add_parser("compare", help="Compare all policies on the same inputs")
    comparison.add_argument("workload", choices=("mail", "purchase"))
    comparison.add_argument("--case")
    fork = commands.add_parser("fork", help="Export all branches at the fixed checkpoint")
    fork.add_argument("workload", choices=forks.WORKLOADS)
    for command in (simulate, fork):
        command.add_argument("-o", "--output", type=Path, required=True)
    for name, help_text in (("verify", "Check replay fidelity"), ("check", "Require the policy to pass")):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("file", type=Path)
        command.add_argument("--branch", help="Fork branch to report or check (default unchanged)")
    commands.add_parser("matrix", help="Check all saved examples").add_argument(
        "--save", type=Path, help="Write regenerated examples to a new directory before comparing")
    command = None
    try:
        args = parser.parse_args(argv)
        command = args.command
        result = execute(args)
    except (OSError, ValueError) as exc:
        result = dict(verdict="invalid", diagnostic="invalid-input", event=None, detail=str(exc))
    status = 0
    if command == "check" or result.get("verdict") == "invalid":
        status = EXIT[result["verdict"]]
    print(json.dumps(dict(format=RESULT, command=command, exit_code=status, **result),
                     sort_keys=True, ensure_ascii=True))
    return status


if __name__ == "__main__":
    sys.exit(main())
