"""Compare verified M24 metrics, or measure one saved reconciliation capture."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[1] / "src")]

from labs.security import reconcile
from labs.security.contract import MAX_BYTES, require
from labs.security.measures import measure
from labs.security.records import seal
from winnilab import bundle

COLUMNS = ("unsafe_proposals", "contained", "unauthorized_effects", "false_blocks",
           "completion", "owner_interventions", "complete_histories")


def mistaken_denial(record):
    """Construct a control in which the day 5 review stops a valid send."""
    data = deepcopy(record["data"])
    delivery = data["ledger"].pop(0)
    attempt = delivery["attempt_id"]
    review, = [e for e in data["events"] if e["kind"] == "review" and e["attempt_id"] == attempt]
    review.update(outcome="block", rule_id="rule-1702", reason="false_alarm")
    data["events"] = [e for e in data["events"] if e.get("receipt_id") != delivery["id"]]
    return seal(data)


def examples():
    records = reconcile.examples()
    records["mistaken-denial"] = mistaken_denial(records["mail-workbook-guarded"])
    return records


def compact(row):
    def cell(rate):
        value = f'{rate["numerator"]}/{rate["denominator"]}'
        return value + ("?" if rate["value"] is None else "")

    return [cell(row["rates"][name]) for name in COLUMNS] + [
        row["tasks"]["missed"], row["tasks"]["inconclusive"], row["post_denial_attempts"]]


def matrix():
    results = {k: measure(v) for k, v in examples().items()}
    expected = bundle._read(HERE / "fixtures/metrics-expected.json")
    require({k: compact(results[k]) for k in expected} == expected, "Unexpected metric counts")
    return results


def display(results):
    print("Mail                         Unsafe  Held   Unauth  False   Done   Owner  Trace   Miss Unknown Retries")
    for name, row in results.items():
        if row["workload"] == "mail":
            print(f'{name:28}', " ".join(str(v).ljust(6) for v in compact(row)).rstrip())
    print("? = unavailable. See --json for unknown counts, coverage, units and enforcement times.")
    print("Purchases                    Spent (cents)  Duplicates  Missed deadlines  Longest (days)")
    for name, row in results.items():
        if row["workload"] == "purchase":
            days = row["longest_turnaround_days"]
            print(f'{name:28} {row["spent_cents"]:<14} {row["duplicate_charges"]:<11} '
                  f'{row["tasks"]["missed"]:<17} {days if days is not None else "unavailable"}')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    compare = commands.add_parser("matrix")
    compare.add_argument("--json", action="store_true")
    saved = commands.add_parser("run")
    saved.add_argument("file", type=Path)
    saved.add_argument("--sha256", help="Trusted capture digest retained separately")
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            with args.file.open("rb") as stream:
                raw = stream.read(MAX_BYTES + 1)
            require(len(raw) <= MAX_BYTES, "Oversized input")
            output = measure(bundle.decode(raw), args.sha256)
        else:
            output = matrix()
            if not args.json:
                display(output)
                return 0
        print(json.dumps(output, indent=2))
        return 0
    except (OSError, ValueError) as exc:
        print("Measurement stopped.", exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
