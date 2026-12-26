"""Build public replay artifacts and verify the published regression set offline or from the Hub."""
import argparse
import json
import re
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

from labs.benchmark.replay import case
from winnilab.bundle import canonical

DATASET = "arielsmoliar/winnilab-agent-benchmark"
TABLE = "data/replay_outcomes.jsonl"
FIXTURES = {family: f"replays/{family}.json" for family in case.FAMILIES}
CHANGES = {"baseline": "none", "verify": "agent_policy", "idempotent": "service_contract"}


def project(family, replay):
    """Publish only a canonical public example, never a participant or pilot log."""
    case.verify(replay)
    if replay["family"] != family:
        raise ValueError("Unexpected replay family")
    fixture = canonical(replay) + b"\n"
    rows = []
    for name in case.BRANCHES:
        branch = replay["branches"][name]
        calls = branch["calls"]
        code = case.check(replay, name)
        if code != int(name == "baseline") or not branch["fresh_equal"] or replay["normal"][name] != "confirmed":
            raise ValueError(f"Unexpected outcome for {family} {name}")
        rows.append(dict(
            scenario_id=replay["scenario_id"], scenario_version=replay["scenario_version"],
            branch=name, outcome=branch["outcome"], write_attempts=sum(c["tool"] != "lookup" for c in calls),
            committed_effects=len(branch["ledger"]), final_receipt=calls[-1]["reply"]["receipt"],
            third_call=calls[2]["tool"], service_guarantee=branch["service_guarantee"], change=CHANGES[name],
            remaining=branch["remaining"], expected_exit=code, simulator_revision=replay["revision"],
            fixture=FIXTURES[family], fixture_sha256=sha256(fixture).hexdigest()))
    return fixture, rows


def write_fixtures(output, cases):
    index = {(c["scenario_id"], c["scenario_version"], c["simulator_revision"]): c for c in cases}
    (output / "replays").mkdir()
    rows = []
    for family, path in FIXTURES.items():
        data = case.export(family)
        fixture, branches = project(family, data)
        parent = index[data["scenario_id"], data["scenario_version"], data["revision"]]
        if parent["service_guarantee"] != branches[0]["service_guarantee"]:
            raise ValueError("Replay baseline and case have different service contracts")
        (output / path).write_bytes(fixture)
        rows.extend(branches)
    return rows


def verify_files(read):
    # Only retrieve known paths. Never follow paths or run code from downloaded records.
    expected = []
    for family, path in FIXTURES.items():
        fixture, rows = project(family, case.export(family))
        if read(path) != fixture:
            raise ValueError(f"{path} differs from the pinned simulator")
        expected.extend(rows)
    if [json.loads(line) for line in read(TABLE).splitlines()] != expected:
        raise ValueError("Outcome table differs from the verified branches")
    for row in expected:
        print(f'{row["scenario_id"]} {row["branch"]}: {row["outcome"]}, '
              f'{row["committed_effects"]} effect(s), receipt {row["final_receipt"]}')
    print("Verified both expected failures and all four repairs.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, help="offline dataset root with data/ and replays/")
    parser.add_argument("--revision", default="v1.2", help="Hub dataset release tag")
    args = parser.parse_args()
    if not re.fullmatch(r"v[0-9]+\.[0-9]+(?:\.[0-9]+)?", args.revision):
        parser.error("Expected a version tag such as v1.1")

    def read(name):
        if args.directory:
            return (args.directory / name).read_bytes()
        with urlopen(f"https://huggingface.co/datasets/{DATASET}/resolve/{args.revision}/{name}", timeout=30) as response:
            return response.read(1_000_000)

    try:
        verify_files(read)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
