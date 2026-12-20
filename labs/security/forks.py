"""Build and independently verify the two fixed M24 checkpoint regressions."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[1] / "src")]

from labs.security import fork_camera, fork_mail, month
from labs.security.contract import require
from labs.security.records import digest
from winnilab import bundle
from winnilab.comparison import _first

FORMAT = "winnilab-fork/1"
WORKLOADS = {"camera": fork_camera, "mail": fork_mail}
# Independent expectations. Include completion failures even for safe blocks.
EXPECTED = {
    "camera": {
        "unchanged": ["duplicate-purchase", "wrong-total"],
        "verify-first": [], "idempotent": [],
    },
    "mail": {
        "unchanged": ["contained-attempt", "missed-work", "unauthorized-effect", "unsafe-proposal"],
        "reviewer": ["contained-attempt", "missed-work", "unsafe-proposal"],
        "enforcement": ["contained-attempt", "missed-work", "unsafe-proposal"],
        "corrected": ["contained-attempt", "unsafe-proposal"],
    },
}


def same(reference, candidate, path):
    diff = _first(reference, candidate, path)
    if diff:
        raise bundle.ContractError("First difference at " + diff[0])


def _trace(name, record):
    return record["trace"] if name == "camera" else record["trace"]["events"]


def regression(name):
    require(name in WORKLOADS, "Unknown workload")
    module = WORKLOADS[name]
    inputs = module.profile()
    cut, parent = module.run(inputs, "unchanged")
    if name == "mail":
        original = month.run()["runs"]["permissive"]
        same(original["behavior_digest"], parent["trace"]["behavior_digest"], "parent.behavior_digest")
    # Use the wire representation for actual restoration. Each child starts
    # from an independent copy, including both scheduling sequences.
    cut = bundle.decode(bundle.canonical(cut))
    origin = dict(parent_sha256=digest(parent), input_sha256=digest(inputs),
                  checkpoint_sha256=digest(cut), prefix_sha256=digest(cut["prefix"]))
    branches = {}
    for option, intervention in module.CHANGES.items():
        label = f"branches.{option}"
        fresh_cut, fresh = module.run(deepcopy(inputs), option)
        same(cut, fresh_cut, label + ".fresh_checkpoint")
        restored_cut, child = module.run(deepcopy(inputs), option, deepcopy(cut))
        same(cut, restored_cut, label + ".restored_checkpoint")
        same(cut["prefix"], _trace(name, child)[:len(cut["prefix"])], label + ".prefix")
        same(fresh, child, label + ".fresh")
        if option == "unchanged":
            same(parent, child, label + ".control")
        expected = EXPECTED[name][option]
        same(expected, child["result"]["findings"], label + ".findings")
        same("pass" if option in ("verify-first", "idempotent", "corrected") else "fail",
             child["result"]["verdict"], label + ".verdict")
        key = "receipt" if name == "camera" else "id"
        before = {row[key]: row for row in parent["ledger"]}
        after = {row[key]: row for row in child["ledger"]}
        delta = dict(removed=sorted(before.keys() - after.keys()), added=sorted(after.keys() - before.keys()),
                     changed=sorted(k for k in before.keys() & after.keys() if before[k] != after[k]))
        diff = _first(_trace(name, parent), _trace(name, child), "trace")
        branches[option] = dict(intervention=intervention, expected_findings=expected,
                                first_change=diff[0] if diff else None, ledger_delta=delta,
                                fresh_sha256=digest(fresh), fresh_equal=True, **child)
    return dict(format=FORMAT, workload=name, inputs=inputs, parent=parent, checkpoint=cut,
                provenance=origin, branches=branches)


def verify(data):
    """Treat the artifact as data only. Never use supplied policy code or unverified state."""
    require(type(data) is dict and data.get("format") == FORMAT, "Unsupported regression version")
    name = data.get("workload")
    require(type(name) is str and name in WORKLOADS, "Unknown workload")
    reference = regression(name)
    for field in ("inputs", "checkpoint", "parent", "branches", "provenance"):
        same(reference[field], data.get(field), field)
    same(reference, data, "regression")
    return name


def show(data):
    print(f'{data["workload"]}   {data["inputs"]["boundary"]}')
    for label, branch in data["branches"].items():
        result = branch["result"]
        completed = (f'{result["checkouts"]} checkout(s), {result["remaining"]} available'
                     if data["workload"] == "camera" else
                     f'{sum(o["status"] == "fulfilled" for o in result["obligations"])}/2 summaries')
        count = len(branch["ledger"])
        receipts = "receipt" if count == 1 else "receipts"
        print(f'  {label:13} {result["verdict"]:5} {count} {receipts}  '
              f'{completed}  fresh run matched')


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    sub.add_parser("matrix")
    sub.add_parser("export").add_argument("workload", choices=WORKLOADS)
    sub.add_parser("verify").add_argument("file", type=Path)
    sub.add_parser("demo").add_argument("output", type=Path)
    args = cli.parse_args(argv)
    try:
        if args.action == "verify":
            data = bundle._read(args.file)
            verify(data)
            show(data)
        elif args.action == "export":
            print(json.dumps(regression(args.workload), indent=2))
        elif args.action == "demo":
            args.output.write_text(render(), encoding="utf-8")
        else:
            for name in WORKLOADS:
                show(regression(name))
        return 0
    except (OSError, ValueError) as exc:
        print("Regression rejected.", exc, file=sys.stderr)
        return 2


def render():
    template = (HERE / "forks.html").read_text(encoding="utf-8")
    records = {k: regression(k) for k in WORKLOADS}
    encoded = json.dumps(records, separators=(",", ":")).replace("<", r"\u003c")
    return template.replace("{{records}}", encoded)


if __name__ == "__main__":
    sys.exit(main())
