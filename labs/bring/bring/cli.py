"""Exit 1 for a failed expectation and 2 for invalid inputs."""
import argparse
import asyncio
import json
from pathlib import Path

from .cases import POLICIES, replay


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return dict(pairs)


def main():
    parser = argparse.ArgumentParser(description="Run a browser scenario against the local examples.")
    parser.add_argument("command", choices=("check",))
    parser.add_argument("scenario", type=Path)
    parser.add_argument("--policy", choices=POLICIES, default="candidate")
    parser.add_argument("--strict", action="store_true", help="Require every check, even omitted ones")
    args = parser.parse_args()
    try:
        with args.scenario.open("rb") as stream:
            raw = stream.read(16385)
        if len(raw) > 16384:
            raise ValueError("Scenario exceeds 16 KiB")
        case = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        row = asyncio.run(replay(case))
    except (ValueError, ImportError, OSError, RecursionError) as error:
        parser.error(str(error))
    print(row["target"], row.get("version", ""), row["service"], row["fault"])
    for name in POLICIES:
        print(name, row[name]["summary"])
    checks = row[args.policy]["checks"]
    failed = False
    print("Checking", args.policy)
    for label, ok in checks.items():
        enabled = args.strict or label in case["require"]
        print(("PASS" if ok else "FAIL") if enabled else "IGNORED", label)
        failed |= enabled and not ok
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
