"""Verify or refresh the synthetic checkpoint example from the repository root."""
import argparse
from pathlib import Path

from export_demo import render
from winnilab import booking, bundle, recording, viewer
from winnilab.comparison import compare

EXAMPLE = Path("examples/booking")
OUTPUT = Path("docs/demos")


def generate():
    source = bundle.load_scenario(EXAMPLE / "scenario.json")
    records = recording.load(EXAMPLE / "recordings.json")
    rows = []
    branches = {}
    for fault in ("none", "before", "after"):
        scenario = source | {"fault": fault}
        parent = booking.run(scenario, recordings=records)
        original = bundle.canonical(parent)
        for policy in ("local", "shared"):
            child = booking.fork(parent, policy)
            fresh = booking.run(scenario | {"policy": policy}, recordings=records)
            comparison = compare(parent, child)
            result = comparison["child"]
            duplicate = policy == "local" and fault == "after"
            expected = {"rooms": 1 + int(duplicate), "receipt": "HH-832" if duplicate else "HH-831",
                        "calls": 1 + int(fault == "after"), "status": "fail" if duplicate else "pass",
                        "policy": policy}
            if (result != expected or bundle.canonical(parent) != original
                    or comparison["equal"] != (policy == "local")
                    or child["behavior_digest"] != fresh["behavior_digest"]
                    or child["lineage"]["parent_digest"] != parent["integrity_digest"]):
                raise RuntimeError(f"Fork verification failed for {policy} / {fault}")
            if fault == "after":
                branches[policy] = {"run": viewer.snapshot(child), "bundle": child,
                                    "comparison": comparison}
            rows.append(f"| {fault} | {policy} | {result['calls']} | {result['rooms']} | "
                        f"{result['receipt']} | {result['status']} |")

    yield "m2.html", render(parent, branches)
    yield "parent.json", original
    for policy, branch in branches.items():
        yield f"{policy}.json", bundle.canonical(branch["bundle"])
    report = f"""# Milestone 2 · Fork verification

[Parent](parent.json) · [Unchanged child](local.json) · [Corrected child](shared.json) · [Tutorial](../tutorials/04-compare.md)

Both children restore the checkpoint before event 6. The first five events are inherited,
including the synthetic planner response at event 2. The first corrected field is
`watch.create` → `output.key`, from `null` to `trip-482`. No operations are unmatched.
Every child matched a fresh run using the same policy. Parent bytes were unchanged.

| Crash | Key policy | Hotel calls | Rooms | Saved receipt | Check |
| --- | --- | ---: | ---: | --- | --- |
{chr(10).join(rows)}

## Behavioral SHA-256 for the post-commit crash

* Parent · `{parent['behavior_digest']}`
* Unchanged · `{branches['local']['bundle']['behavior_digest']}`
* Corrected · `{branches['shared']['bundle']['behavior_digest']}`

Each child carries its own integrity digest and references the parent digest in lineage.
The control has identical behavior and distinct integrity. Compare with
`PYTHONPATH=src python3 tools/verify_m2.py`. Use `--write` only to refresh reviewed fixtures.
"""
    yield "comparison.md", report.encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    options = parser.parse_args()
    for name, payload in generate():
        path = OUTPUT / name
        if options.write:
            path.write_bytes(payload)
        if path.read_bytes() != payload:
            raise SystemExit(f"Stale demo artifact: {path}")
        print(f"Verified {path}")
