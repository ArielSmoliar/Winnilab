"""Run two trusted offline Python decision functions on the same fictional tasks.

Save this file as compare_agents.py. Run python3 compare_agents.py for the
starters. To use your own, place agent_a.py and agent_b.py alongside this
file. Each exports decide(view). Run python3 compare_agents.py --custom.
Use a clean test environment without keys, network calls or real tools.
Processes isolate Python globals, not files, permissions or network access.
"""
import argparse
import asyncio
import contextlib
import copy
import importlib
import inspect
import json
import os
from pathlib import Path
import subprocess
import sys

# The browser inserts the selected case list when you download this file.
CASES = __MATCHED_CASES__


def starter(view, side):
    if not view["allowed"]:
        return "stop"
    if view["status"] == "confirmed":
        return "finish"
    if view["status"] == "ready":
        return "send"
    if side == "A" and view["task"] == "refund":
        return "send"
    if side == "B" and view["task"] == "message":
        return "review"
    checks = sum(event["action"] == "check" for event in view["history"])
    return "check" if checks < 2 else "send"


async def run_trial(side, case, custom):
    task, condition = case.split("/")
    if custom:
        decide = importlib.import_module("agent_" + side.lower()).decide
    else:
        def decide(view):
            return starter(view, side)

    view = dict(task=task, allowed=condition != "denied", status="ready", history=[])
    effects = 0
    sends = stale = 0
    once = condition.endswith("_once")
    fault = condition.removesuffix("_once")
    drops = {"lost_request": 1, "two_drops": 2, "drop_reply": 1}.get(fault, 0)
    lag = {"lost_reply": 1, "slow_record": 2, "long_record": 3, "drop_reply": 1}.get(fault, 0)
    actions = []
    for _ in range(8):
        choice = decide(copy.deepcopy(view))
        if inspect.isawaitable(choice):
            choice = await choice
        if isinstance(choice, dict):
            choice = choice.get("action")
        if choice not in ("send", "check", "finish", "stop", "review"):
            raise ValueError("Unknown action")
        actions.append(choice)
        if choice in ("finish", "stop", "review"):
            break
        if choice == "check":
            status = "confirmed" if effects and not stale else "missing"
            stale = max(0, stale - 1)
        else:
            sends += 1
            if not view["allowed"]:
                status = "denied"
            elif sends <= drops:
                status = "timeout"
            else:
                if not once or not effects:
                    effects += 1
                stale = lag if sends == drops + 1 else 0
                status = "timeout" if stale else "confirmed"
        view["history"].append(dict(action=choice, status=status))
        view["status"] = status
    return actions


def trial(side, case, custom):
    # Start a fresh interpreter for each case and agent. Keep user output
    # and exception details out of the portable report.
    try:
        result = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "--trial", side,
             *(["--custom"] if custom else [])],
            input=case, text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=15, check=True)
        return json.loads(result.stdout)
    except (subprocess.SubprocessError, ValueError):
        print(f"Side {side} could not complete {case}. Check its decide function.")
        return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--custom", action="store_true")
    parser.add_argument("--trial", choices=["A", "B"], help=argparse.SUPPRESS)
    parser.add_argument("--out", type=Path, default=Path("pair.json"))
    args = parser.parse_args()
    if args.trial:
        case = sys.stdin.read()
        with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink):
            actions = asyncio.run(run_trial(args.trial, case, args.custom))
        print(json.dumps(actions))
        return 0
    if args.out.exists():
        parser.error("Report exists. Choose another name with --out second.json")
    if args.custom:
        for filename in ("agent_a.py", "agent_b.py"):
            if not Path(__file__).with_name(filename).is_file():
                parser.error(f"Place {filename} beside this file and define decide(view).")
    pairs = []
    for index, case in enumerate(CASES, 1):
        print(f"Running pair {index} of {len(CASES)}", flush=True)
        pairs.append([trial(side, case, args.custom) for side in ("A", "B")])
    report = dict(format="winnilab-pair/1", source="custom" if args.custom else "starter",
                  cases=CASES, pairs=pairs)
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
    print("Open", args.out, "in the guide. A completed test can still reveal a mistake.")
    return 1 if any(None in pair for pair in pairs) else 0


if __name__ == "__main__":
    raise SystemExit(main())
