"""Recompute Fork Lab comparisons and check each branch against an independent run."""
import argparse
from collections import Counter
from copy import deepcopy
from pathlib import Path

from winnilab import bundle
from bring import forking
from bring.fork_cli import exhibit, read

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "docs/demos"
EXAMPLES = (("camera", "Camera rental"), ("library", "Library loans"),
            ("recorded", "Recorded summary"))


def artifacts():
    examples, outcomes = [], Counter()
    unchanged = 0
    for slug, name in EXAMPLES:
        case = read(HERE / "fork_cases" / f"{slug}.json")
        example = exhibit(case, name)
        parent = forking.run(case)
        examples.append(example)
        assert parent["verdict"] == "fail"
        for checkpoint in example["checkpoints"]:
            snap = parent["checkpoints"][checkpoint["id"]]
            index = snap["agent"]["index"]
            for branch in checkpoint["branches"]:
                expected = deepcopy(case)
                expected["orders"][index]["policy"] = branch["policy"]
                fresh = forking.run(expected)
                child = forking.fork(parent, checkpoint["id"], branch["policy"])
                assert bundle.canonical(child) == bundle.canonical(fresh)
                assert child["checkpoints"][checkpoint["id"]] == snap
                assert branch["fresh_digest"] == fresh["digest"]
                assert branch["matches_fresh"] and branch["branch"]["digest"] == fresh["digest"]
                assert branch["same_as_parent"] == (expected == case)
                if expected == case:
                    unchanged += 1
                    assert bundle.canonical(child) == bundle.canonical(parent)
                outcomes[child["verdict"]] += 1
        assert parent == forking.run(case)
    assert unchanged == 12 and sum(outcomes.values()) == 36
    print(f"{unchanged} unchanged forks reproduced the parent. All 36 matched fresh runs. {dict(outcomes)}")
    return {"m14.json": {"examples": examples}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Refresh the reviewed fixtures")
    write = parser.parse_args().write
    for name, obj in artifacts().items():
        payload = bundle.canonical(obj)
        if write:
            (OUT / name).write_bytes(payload)
        elif (OUT / name).read_bytes() != payload:
            raise SystemExit(f"Unexpected {name} changes. Review before updating.")
