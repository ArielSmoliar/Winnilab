"""Recompute the published population, saved regression, SDK and branch evidence."""
import argparse
import json
from pathlib import Path

from bring import living, world
from bring.living_sdk import cautious, connect


def evidence():
    population = living.sweep()
    assert population["worlds"] == 100 and population["executions"] == 300
    assert population["totals"]["cached"]["unauthorized"] > 0
    assert population["totals"]["ask"]["violations"] == 0
    parent = world.run()
    fresh = {p: world.run(policy=p) for p in world.POLICIES}
    forks = {p: world.fork(parent, 8, p) for p in world.POLICIES}
    assert forks["cached"] == parent
    long = world.run(days=90)
    for result in [*fresh.values(), *forks.values(), long]:
        assert world.replay(result) == result
    assert forks["verify"]["metrics"]["conflicts"] == 1
    assert fresh["verify"]["metrics"]["conflicts"] == 0
    assert fresh["ask"]["metrics"]["missed"] == fresh["ask"]["metrics"]["violations"] == 0
    apps = {s: world.run(decide=connect(s)) for s in ("adk", "openai")}
    assert apps["adk"] == apps["openai"] == world.run(decide=cautious)

    def summaries(group):
        return {k: {"metrics": report["metrics"], "digest": report["digest"]}
                for k, report in group.items()}

    return {"m122.json": dict(population=population, fresh=summaries(fresh),
                              after_day_8=summaries(forks),
                              offline_sdk=summaries(apps), ninety_days=long["digest"]),
            "m122-regression.json": fresh["ask"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    write = parser.parse_args().write
    for name, data in evidence().items():
        path = Path(__file__).resolve().parents[2] / "docs/demos" / name
        payload = json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n"
        if write:
            path.write_text(payload)
        elif path.read_text() != payload:
            raise SystemExit(f"Review changed simulation data for {name}")
        print(f"{name} verified")
