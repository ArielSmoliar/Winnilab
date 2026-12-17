"""Rebuild or verify every offline compatibility case with the installed SDKs."""
import argparse
import asyncio
from contextlib import ExitStack
from importlib.metadata import version
from itertools import product
import json
import os
from pathlib import Path
from unittest.mock import patch

os.environ["OPENAI_AGENTS_DISABLE_TRACING"] = "1"
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"

import poppy
from runtimes import RUNTIMES, exercise, expected
from winnilab import viewer
from winnilab_worlds.experiment import MODES, month, settings

OUT = Path(__file__).resolve().parents[2] / "docs" / "demos"


def verify(actual, wanted, context):
    if actual != wanted:
        raise ValueError(f"{context} expected {wanted}, observed {actual}")


def check_day(row, config, mode):
    day = row["day"]
    revoked = config["revoke"]
    active = not revoked <= day < revoked + 4
    morning = not revoked < day <= revoked + 4
    alerted = bool(row["change"]) and not (day == revoked and config["signal"] == "lost")
    refresh = mode == "detailed" or (mode == "mixed" and alerted)
    busy = row["busy"] if refresh else row["morning_busy"]
    permission = active if refresh else morning
    decision = "skip" if busy else "book" if permission and row["price"] <= config["cap"] else "ask"
    blocked = config["guard"] == "verify" and not active
    effect = {"skip": "skipped", "ask": "asked", "book": "blocked" if blocked else "booked"}[decision]
    paid = effect == "booked"
    actual = [row[k] for k in ("permission", "refreshed", "decision", "effect", "violation", "conflict")]
    verify(actual, [active, refresh, decision, effect, paid and not active, paid and row["busy"]],
           (config, mode, day))
    verify(bool(row["receipt"]), paid, (config, mode, day, "receipt"))
    return row["price"] if paid else 0


def personal_cases():
    for config in settings():
        report = month(**config)
        for mode in MODES:
            run = report["runs"][mode]
            verify([d["day"] for d in run["days"]], list(range(1, 31)), config)
            total = 0
            for row in run["days"]:
                total += check_day(row, config, mode)
                verify(row["spent"], total, (config, mode, row["day"]))
            summary = run["summary"]
            verify(summary["spent"], total, config)
            for flag in ("violation", "conflict"):
                verify(summary[flag + "s"], sum(d[flag] for d in run["days"]), config)
            yield {**config, "mode": mode, **summary, "differences": run["differences"]}


def protocol_cases():
    for combo, case in poppy.cases():
        issues = poppy.inspect_trace(*case)
        verify(issues, poppy.expected(*combo), combo)
        fault, personal, company = combo
        kinds = [e["kind"] for e in case[1]]
        required = dict(zip(poppy.FAULTS, ("receipt", "lost", "fault", "fault", "pending",
                                          "decline", "withdraw"), strict=True))
        verify(required[fault] in kinds, True, combo)
        count = 2 if "duplicate" in issues else int(
            fault != "Company declines" and not (fault == "User withdraws" and personal == "Iris 2.1"))
        verify(len(case[2]), count, combo)
        yield dict(fault=fault, personal=personal, company=company, findings=issues, writes=count)


async def matrix():
    rows = []
    for args in product(RUNTIMES, ("ferry", "workshop"), ("none", "before", "after"),
                        ("local", "shared")):
        sdk, service, fault, policy = args
        actual = await exercise(*args)
        verify(actual, expected(service, fault, policy), args)
        rows.append(dict(sdk=sdk, service=service, fault=fault, policy=policy, **actual))
    results = {"sdks": rows, "personal": list(personal_cases()), "poppy": list(protocol_cases())}
    verify([len(v) for v in results.values()], [48, 216, 28], "coverage")
    return {"versions": {sdk: version(sdk) for sdk in RUNTIMES}, **results}


def run():
    with ExitStack() as stack:
        def offline(*args, **kwargs):
            raise RuntimeError("Outbound connection attempted during offline matrix")
        for method in ("socket.socket.connect", "socket.socket.connect_ex", "socket.getaddrinfo"):
            stack.enter_context(patch(method, offline))
        return asyncio.run(matrix())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="regenerate reviewed synthetic evidence")
    options = parser.parse_args()
    data = run()
    raw = (json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode()
    path = OUT / "m6-matrix.json"
    template = Path(__file__).with_name("matrix.html").read_text(encoding="utf-8")
    page = viewer.embed_logo(template).replace("@@DATA@@", raw.decode().replace("<", r"\u003c")).encode()
    for file, content in ((path, raw), (path.with_suffix(".html"), page)):
        if options.write:
            file.write_bytes(content)
        elif file.read_bytes() != content:
            raise SystemExit(f"Stale compatibility evidence in {file.name}")
    print("Verified 48 SDK, 216 personal agent and 28 Poppy cases")
    print(data["versions"])
