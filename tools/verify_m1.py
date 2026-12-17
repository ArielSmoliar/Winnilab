"""Run from the repository root with PYTHONPATH=src python tools/verify_m1.py."""
import argparse
from copy import deepcopy
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from winnilab import bundle

INPUT = Path("examples/booking/scenario.json")
OUTPUT = Path("docs/demos")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def cli(expected, *args):
    result = subprocess.run([sys.executable, "-m", "winnilab", *args],
                            capture_output=True, text=True, timeout=30)
    message = (result.stdout + result.stderr).strip()
    require(result.returncode == expected, f"{args} returned {result.returncode}: {message}")
    return message


def matrix(folder, scenario):
    rows = []
    for policy in ("local", "shared"):
        for fault in ("none", "before", "after"):
            source = folder / "case.json"
            source.write_bytes(bundle.canonical(scenario | {"policy": policy, "fault": fault}))
            output = folder / f"{policy}-{fault}.json"
            duplicate = policy == "local" and fault == "after"
            cli(int(duplicate), "run", source, "-o", output)
            run = bundle.load_bundle(output, execute=True)
            state = dict(run["initial_state"])
            events = run["events"]
            for event in events:
                state.update(event["changes"])
            rooms = state["rooms"]
            calls = sum(e["operation"] == "reserve.send" for e in events)
            crash = [e["at_ms"] for e in events if e["operation"] == "process.exit"]
            recovery = [e["at_ms"] for e in events if e["operation"] == "recovery.start"]
            result = run["checks"]["status"]
            require((len(crash) == int(fault != "none") and
                     recovery == [t + 2000 for t in crash] and
                     calls == 1 + int(fault == "after") and
                     len(rooms) == 1 + int(duplicate) and
                     all(room["price_cents"] == 19800 for room in rooms) and
                     state["receipt"] == rooms[-1]["id"] == ("HH-832" if duplicate else "HH-831")
                     and result == ("fail" if duplicate else "pass")), output.name)
            rows.append(f"| {policy} | {fault} | {calls} | {len(rooms)} | {state['receipt']} | {result} |")
    return rows


def verify(folder):
    digests = set()
    for i in range(100):
        path = folder / f"run-{i}.json"
        cli(1, "run", INPUT, "-o", path)
        run = bundle.load_bundle(path, execute=True)
        digests.add(run["behavior_digest"])
    require(len(digests) == 1, "Non-repeatable behavior")
    require(len(run["events"]) == 32 and run["checks"]["status"] == "fail", "Expected failed run")
    cli(0, "replay", path)
    changed = deepcopy(run)
    changed["events"][4]["output"]["key"] = "deliberate-change"
    changed["behavior_digest"] = bundle.behavior_digest(changed)
    changed["integrity_digest"] = bundle.integrity_digest(changed)
    mutation = folder / "mutation.json"
    mutation.write_bytes(bundle.canonical(changed))
    message = cli(2, "replay", mutation)
    require("output.key" in message, f"Missing field diagnosis: {message}")
    results = matrix(folder, bundle.load_scenario(INPUT))
    report = f"""# Milestone 1 replay evidence

[Run file](booking.json) · [Input](../../examples/booking/scenario.json) · [Verification source](../../tools/verify_m1.py)

100 separate processes generated 32 events each. All 100 reported the failed check.
One behavioral digest appeared across the 100 runs. A separate process reproduced it.

`{run['behavior_digest']}`

Changing event 5's output key and recalculating both digests produced a replay mismatch at `output.key`.
Every injected crash triggered one recovery exactly 2,000 virtual milliseconds later.

| Key policy | Crash | Hotel calls | Rooms at $198 | Saved receipt | Check |
| --- | --- | ---: | ---: | --- | --- |
{chr(10).join(results)}

Reproduce from the repository root with `PYTHONPATH=src python3 tools/verify_m1.py`.
Use `--write` to refresh the synthetic run and this report after reviewing an intentional change.
"""
    return {"booking.json": bundle.canonical(run), "results.md": report.encode()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        artifacts = verify(Path(directory))
    for name, data in artifacts.items():
        target = OUTPUT / name
        if args.write:
            target.write_bytes(data)
        require(target.read_bytes() == data, f"Stale evidence: {target}")
    print(artifacts["results.md"].decode())
