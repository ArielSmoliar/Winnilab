"""Generate the distributable example and its offline demo. No model is loaded."""
import argparse
from pathlib import Path

from export_demo import render
from winnilab import booking, bundle, comparison, recording, viewer


def artifacts():
    source = Path("examples/booking")
    scenario = bundle.load_scenario(source / "scenario.json")
    records = recording.load(source / "recordings-real.json")
    if len(records) != 1 or records[0]["source"] != "model":
        raise ValueError("The candidate needs the reviewed real recording")
    parent = booking.run(scenario, recordings=records)
    branches = {}
    for policy in ("local", "shared"):
        child = booking.fork(parent, policy)
        report = comparison.compare(parent, child)
        direct = booking.run(scenario | {"policy": policy}, recordings=records)
        if (report["equal"] != (policy == "local")
                or child["behavior_digest"] != direct["behavior_digest"]
                or report["child"]["rooms"] != (2 if policy == "local" else 1)):
            raise ValueError(f"Unexpected {policy} fork")
        branches[policy] = {"bundle": child, "run": viewer.snapshot(child), "comparison": report}
    yield "release.json", bundle.canonical(parent)
    yield "handoff.json", bundle.canonical(branches["shared"]["bundle"])
    yield "m3.html", render(parent, branches)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    options = parser.parse_args()
    for name, data in artifacts():
        path = Path("docs/demos") / name
        if options.write:
            path.write_bytes(data)
        if path.read_bytes() != data:
            raise SystemExit(f"Stale release evidence: {path}")
        print(f"Verified {name}")
