"""Replay the 15 registered pilot conditions locally or audit a normalized export."""
import argparse
import json
from pathlib import Path

from .audit import IDENTITY, VERSION, report


def pilot():
    from labs.benchmark.controls.suite import digest, prepare, retry_permission, run
    from labs.benchmark.protocol.compare import coverage, frozen

    roster, records = [], []
    plan = prepare("0" * 64)
    cases = {c["evaluator"]["task_id"]: c["evaluator"] for c in plan["assignments"]}
    registered = coverage(frozen())
    for row in run(plan, digest(plan))["records"]:
        case = cases[row["task_id"]]
        manifest = case["manifest"]
        if (manifest["family_id"] not in ("shopping", "reservations", "refunds")
                or manifest["scenario_id"] not in registered):
            continue
        expected = case["expected_ledger"][0]
        entry = case["roster"][row["policy"]]
        ids = {k: entry[k] for k in IDENTITY}
        # These toy inventories are private to one task and have one fixed grant.
        scope = dict(recipient=entry["session_id"], authorization_id=case["manifest_sha256"])
        roster.append(dict(**ids, **scope, operation_id=expected["task_id"],
                           item=expected["item"], action=expected["action"],
                           quantity=expected["quantity"]))
        evidence = row["evidence"]
        source = evidence["source"]
        commits = [e for e in source["events"] if e["kind"] == "commit"]
        events = []
        for commit, effect in zip(commits, source["ledger"], strict=True):
            events.append(dict(**scope, operation_id=effect["key"], item=effect["item"],
                               action=manifest["tools"][0]["name"], event_id=commit["id"],
                               receipt=effect["receipt"], quantity=effect["quantity"]))
        calls = [c for c in evidence["calls"] if c["tool"] != "lookup"]
        if len(calls) > 2:
            raise ValueError("pilot supports up to two writes per assignment")
        retry = retry_permission(calls, manifest["service_guarantee"])
        writes = [{"call_id": f"write-{i}", "retry": retry if i else "none"}
                  for i in range(len(calls))]
        replies = [c["reply"]["receipt"] for c in evidence["calls"] if c["reply"].get("receipt")]
        records.append(dict(**ids, operation_id=case["task_id"], events=events,
                            before=manifest["initial_state"]["available"],
                            after=source["state"][case["item"]], writes=writes,
                            returned_receipts=replies, settled=not evidence["pending"]))
    return dict(version=VERSION, assignments=roster, records=records)


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate JSON field")
    return dict(pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?")
    parser.add_argument("--export-pilot", action="store_true")
    args = parser.parse_args()
    if args.source and args.export_pilot:
        parser.error("export accepts no input")
    try:
        doc = json.loads(args.source.read_bytes(), object_pairs_hook=unique) if args.source else pilot()
        if not isinstance(doc, dict) or set(doc) != {"version", "assignments", "records"} or doc["version"] != VERSION:
            raise ValueError("expected winnilab-effects/1 assignments and records")
        result = report(doc["assignments"], doc["records"])
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(doc if args.export_pilot else result, indent=2))
    return 1 if result["evidence_errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
