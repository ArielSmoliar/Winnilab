"""Recompute the two-agent ordering matrix and the checked-in browser data."""
import argparse
from pathlib import Path

from winnilab import bundle

from regression import team
from regression.team_cli import paired_runs

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "docs/demos/m141.json"


def example(case, expected, duplicates, retries):
    rows = list(paired_runs(case))
    assert len(rows) == len({r["parent"]["schedule"] for r in rows}) == expected
    assert sum(row["parent"]["verdict"] == "fail" for row in rows) == duplicates
    assert sum(e["stage"] == "retry" and e["action"] == "reused"
               for row in rows for e in row["parent"]["events"]) == retries
    for row in rows:
        parent, branch = row["parent"], row["branch"]
        assert bundle.canonical(team.fork(parent, "local")) == bundle.canonical(parent)
        assert bundle.canonical(team.run(case, parent["schedule"], "shared")) == bundle.canonical(branch)
        assert all(agent["verdict"] == "pass" for agent in parent["agents"].values())
        assert bool(parent["conflict"]) == (len(parent["ledger"]) == 2)
        assert len(branch["ledger"]) == 1 and branch["ledger"][0]["amount_cents"] == case["amount_cents"]
        assert branch["verdict"] == "pass" and branch["conflict"] is None
    print(f'{case["fault"]}: {duplicates}/{expected} duplicates, {retries} retries, all forks verified')
    return {"case": case, "rows": rows}


def artifacts():
    case = bundle._read(HERE / "team.json")
    return {"examples": [example(case, 126, 115, 121),
                         example(dict(case, fault="none"), 70, 60, 0)]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Refresh reviewed evidence")
    args = parser.parse_args()
    data = bundle.canonical(artifacts())
    if args.write:
        OUT.write_bytes(data)
    elif data != OUT.read_bytes():
        raise SystemExit("Team Lab results changed. Review before updating.")
