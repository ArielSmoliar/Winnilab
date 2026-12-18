"""Run a one-order inventory experiment against independent local services."""
import argparse
import asyncio
import json
from pathlib import Path
import sys

from .inventory import Inventory
from .service import _unique_fields
from .transports import connect


def select(tools, effect, name):
    choices = [n for n, spec in tools.items() if spec["effect"] == effect]
    if name is None and len(choices) == 1:
        name = choices[0]
    if name not in choices:
        raise ValueError(f"Specify a {effect} tool from {choices}")
    spec = tools[name]
    field = next((k for k, source in spec["reply"].items() if source == "receipt"), None)
    if not field:
        raise ValueError(f"Expose receipt in {name}'s reply for this comparison")
    return name, field


async def trial(config, *, item, qty=1, key="kit-42", write=None, read=None,
                fault="normal", attempt=1, policy="retry", transport="both"):
    """The example caller checks the order once and can retry the write once."""
    if policy not in ("retry", "recover") or transport not in ("http", "mcp", "both"):
        raise ValueError("Choose retry or recover and http, mcp or both")
    Inventory(config)
    tools = config["tools"]
    write, write_field = select(tools, "debit", write)
    read, read_field = select(tools, "lookup", read)
    if item not in config["state"]:
        raise ValueError(f"Choose an item in {list(config['state'])}")
    if type(qty) is not int or qty < 1 or qty > config["state"][item]:
        raise ValueError("Order quantity must be positive and fit the initial inventory")
    if fault == "normal" and attempt != 1:
        raise ValueError("Choose a fault before changing the attempt")
    fault_spec = None if fault == "normal" else dict(
        kind=fault, operation=read if fault == "stale_read" else write, attempt=attempt)
    Inventory(config, fault_spec)
    order = dict(key=key, item=item, quantity=qty)
    runs = {}
    for protocol in ("http", "mcp") if transport == "both" else (transport,):
        async with connect(protocol, config, fault_spec) as client:
            discovered = await client.tools()
            if sorted(t["name"] for t in discovered) != sorted(tools):
                raise ValueError("Discovered tools differ from the service definition")
            calls = []

            async def call(name, field):
                args = {alias: order[source] for source, alias in tools[name]["args"].items()}
                reply = await client.invoke(name, args)
                calls.append(dict(tool=name, args=args, reply=reply))
                return reply.get(field)

            first = await call(write, write_field)
            lookup = await call(read, read_field)
            # Keep M11's two policies. A single confirmed receipt suffices in
            # recover mode because each trial starts with a fresh inventory.
            receipt = (first or lookup) if policy == "recover" else (first if first == lookup else None)
            if not receipt:
                receipt = await call(write, write_field)
            result = await client.snapshot()

        ledger = result["ledger"]
        expected = config["state"].copy()
        expected[item] -= qty
        checks = dict(single_commit=len(ledger) == 1,
                      correct_order=bool(ledger) and all(ledger[0][k] == v for k, v in order.items()),
                      matching_receipt=bool(ledger) and receipt == ledger[0]["receipt"],
                      stock=result["state"] == expected)
        verdict = "pass" if all(checks.values()) else "fail"
        if fault_spec and not result["fired"]:
            verdict = "inconclusive"
        runs[protocol] = dict(**result, calls=calls, receipt=receipt, checks=checks, verdict=verdict)

    reference = next(iter(runs.values()))
    match = runs["http"] == runs["mcp"] if transport == "both" else None
    return dict(order=order, policy=policy, fault=fault_spec, runs=runs, match=match,
                verdict="fail" if match is False else reference["verdict"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("service", type=Path)
    parser.add_argument("--item", required=True)
    parser.add_argument("--key", default="kit-42")
    parser.add_argument("--qty", type=int, default=1)
    parser.add_argument("--write", help="Name of the debit tool if several exist")
    parser.add_argument("--read", help="Name of the lookup tool if several exist")
    parser.add_argument("--transport", choices=["http", "mcp", "both"], default="both")
    parser.add_argument("--policy", choices=["retry", "recover"], default="retry")
    parser.add_argument("--fault", choices=["normal", "lost_reply", "stale_read"], default="normal")
    parser.add_argument("--attempt", type=int, default=1)
    parser.add_argument("--report", type=Path, help="New file for the complete comparison")
    options = vars(parser.parse_args())
    path, report = options.pop("service"), options.pop("report")
    try:
        config = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_fields)
        result = asyncio.run(trial(config, **options))
        if report:
            with report.open("x", encoding="utf-8") as stream:
                json.dump(result, stream, indent=2)
                stream.write("\n")
    except Exception as exc:
        print(f"Cannot run comparison: {exc}", file=sys.stderr)
        return 2
    for name, run in result["runs"].items():
        ids = ", ".join(row["receipt"] for row in run["ledger"])
        print(f"{name.upper()} {run['verdict'].upper()} · {ids} · {run['state']}")
    if result["match"] is not None:
        print("Runs match" if result["match"] else "Runs differ")
    return {"pass": 0, "fail": 1, "inconclusive": 3}[result["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
