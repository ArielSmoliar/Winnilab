"""Re-execute the full matrix with outbound sockets disabled. Compare portable output."""
import argparse
import asyncio
from contextlib import ExitStack
from itertools import groupby
import json
import os
from pathlib import Path
from unittest.mock import patch

os.environ["OPENAI_AGENTS_DISABLE_TRACING"] = "1"

from bring.cases import POLICIES, SDKS, compare, scenario, scenarios
from bring.report import render

OUT = Path(__file__).resolve().parents[2] / "docs/demos"


async def matrix():
    rows = []
    for target, service, fault in scenarios():
        row = await compare(target, service, fault)
        for policy in POLICIES:
            checks = row[policy]["checks"]
            expected = policy == "candidate" or fault == "No fault" or (
                target in SDKS and (fault == "Request lost" or
                                     (fault == "Late arrival" and service == "Workshop")))
            if not checks or all(checks.values()) != expected:
                raise ValueError((target, service, fault, policy, checks))
        rows.append(row)
    if len(rows) != 35:
        raise ValueError("Expected 35 pairs")
    return rows


def offline(*args, **kwargs):
    raise RuntimeError("Outbound call in offline examples")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    with ExitStack() as stack:
        for method in ("socket.socket.connect", "socket.socket.connect_ex", "socket.getaddrinfo"):
            stack.enter_context(patch(method, offline))
        rows = asyncio.run(matrix())
    for name, group in groupby(rows, lambda row: row["target"]):
        pairs = list(group)
        print(name, len(pairs), "pairs,", sum(not all(row["baseline"]["checks"].values())
              for row in pairs), "baseline failures")
    example = next(row for row in rows if row["target"] == "poppy" and row["fault"] == "Lost confirmation")
    for name, data in (("m9.json", json.dumps(scenario(example), indent=2) + "\n"),
                       ("m9.html", render(rows))):
        path = OUT / name
        if args.write:
            path.write_bytes(data.encode())
        elif path.read_bytes() != data.encode():
            raise SystemExit(f"Stale artifact {name}")
    print("Verified 35 pairs · 70 offline runs")
