"""Control a fresh local Service Lab test from a CLI or MCP stdio client."""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path
import sys

from .inventory import Inventory, _text
from .service import _unique_fields
from .transports import _mcp
from .trial import select, trial

FORMAT = "winnilab-regression/1"
MAX_FILE = 1024 * 1024
POLICIES = ("retry", "recover")
FAULTS = ("normal", "lost_reply", "stale_read")
REQUIRED = ("service", "key", "item", "qty", "fault", "attempt", "policy")
TOOLS = {
    "discover": "Get an example case, supported faults and policies.",
    "validate": "Check a case without opening a service. Discover its inventory tools.",
    "run": "Run one isolated case. Inspect verdict, events, checks, ledger and regression.",
    "save": "Run a case and return its portable regression JSON for the client to persist.",
    "check": "Rerun a saved regression, verify its digest and return the full verdict.",
}


def example():
    return dict(
        service=dict(state={"camera": 4}, tools={
            "checkout": dict(description="Check out equipment for an order.", effect="debit",
                             args=dict(key="order", item="item", quantity="qty"),
                             reply=dict(receipt="receipt", available="remaining")),
            "find_order": dict(description="Look up the most recent checkout for an order.",
                               effect="lookup", args=dict(key="order"),
                               reply=dict(receipt="receipt", available="remaining")),
        }),
        key="kit-42", item="camera", qty=1, fault="lost_reply", attempt=1, policy="retry",
    )


def validate(case):
    if (type(case) is not dict or not set(REQUIRED) <= case.keys()
            or case.keys() - set(REQUIRED) - {"write", "read"}):
        raise ValueError(f"Case requires {', '.join(REQUIRED)}. Only write and read are optional.")
    service = case["service"]
    inventory = Inventory(service)
    if not _text(case["key"]):
        raise ValueError("key needs 1–256 printable characters")
    if not _text(case["item"]) or case["item"] not in service["state"]:
        raise ValueError("item must name an inventory item")
    if type(case["qty"]) is not int or not 1 <= case["qty"] <= service["state"][case["item"]]:
        raise ValueError("qty must be a positive integer within initial stock")
    if case["policy"] not in POLICIES or case["fault"] not in FAULTS:
        raise ValueError(f"Choose a policy from {POLICIES} and a fault from {FAULTS}")
    if type(case["attempt"]) is not int or not 1 <= case["attempt"] <= 10_000:
        raise ValueError("attempt must be an integer from 1 to 10000")
    if case["fault"] == "normal" and case["attempt"] != 1:
        raise ValueError("Normal delivery requires attempt 1")
    for field, effect in (("write", "debit"), ("read", "lookup")):
        if field in case and type(case[field]) is not str:
            raise ValueError(f"{field} must be a tool name")
        select(service["tools"], effect, case.get(field))
    # Keep the generated, pretty-printed regression readable by the CLI.
    if len(json.dumps({"case": case}, indent=2)) > MAX_FILE - 1024:
        raise ValueError("Use a smaller service so the regression fits in 1 MiB")
    return {"valid": True, "tools": inventory.tools()}


async def run(case):
    validate(case)
    # MCP controls the runner. Both control paths exercise the same loopback service.
    options = case.copy()
    service = options.pop("service")
    result = await trial(service, transport="http", **options)
    report = dict(case=case, **result["runs"]["http"])
    data = json.dumps(report, sort_keys=True, separators=(",", ":")).encode()
    report["regression"] = dict(format=FORMAT, case=case, verdict=report["verdict"],
                                digest=hashlib.sha256(data).hexdigest())
    return report


async def execute(name, arguments):
    key = "regression" if name == "check" else "case"
    if name not in TOOLS or set(arguments) != (set() if name == "discover" else {key}):
        raise ValueError("Use discover to see runner tools and their arguments")
    if name == "discover":
        return dict(tools=TOOLS, example=example(), faults=list(FAULTS), policies=list(POLICIES))
    data = arguments[key]
    if name == "validate":
        return validate(data)
    if name == "check":
        if (type(data) is not dict or set(data) != {"format", "case", "verdict", "digest"}
                or data["format"] != FORMAT):
            raise ValueError(f"Expected a {FORMAT} regression with format, case, verdict and digest")
        report = await run(data["case"])
        if data != report["regression"]:
            raise ValueError("Regression differs from saved evidence. Run the case and inspect the new events.")
        return report
    report = await run(data)
    return report["regression"] if name == "save" else report


async def serve():
    mcp = _mcp()
    from mcp.server import Server

    server = Server("winnilab-runner")
    case = dict(type="object", required=list(REQUIRED), additionalProperties=False, properties={
        "service": dict(type="object", description="Inline Service Lab definition with state and tools"),
        "key": dict(type="string", minLength=1, maxLength=256),
        "item": dict(type="string", minLength=1, maxLength=256),
        "qty": dict(type="integer", minimum=1),
        "policy": dict(type="string", enum=list(POLICIES)),
        "fault": dict(type="string", enum=list(FAULTS)),
        "attempt": dict(type="integer", minimum=1, maximum=10_000),
        "write": dict(type="string"), "read": dict(type="string"),
    })

    @server.list_tools()
    async def tools():
        result = []
        for name, description in TOOLS.items():
            properties = {"case": case}
            if name == "check":
                properties = {"regression": dict(type="object", description="JSON returned by save")}
            elif name == "discover":
                properties = {}
            schema = dict(type="object", properties=properties, required=list(properties),
                          additionalProperties=False)
            result.append(mcp.Tool(name=name, description=description, inputSchema=schema))
        return result

    @server.call_tool()
    async def call(name, arguments):
        return await execute(name, arguments)

    async with mcp.stdio_server() as (reader, writer):
        await server.run(reader, writer, server.create_initialization_options())


def read(path):
    if path == "-":
        raw = sys.stdin.buffer.read(MAX_FILE + 1)
    else:
        with Path(path).open("rb") as f:
            raw = f.read(MAX_FILE + 1)
    if len(raw) > MAX_FILE:
        raise ValueError("Input must fit in 1 MiB")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("mcp", help="Serve control tools over local stdio")
    for name, help_text in TOOLS.items():
        command = commands.add_parser(name, help=help_text)
        if name == "discover":
            command.add_argument("--example", action="store_true", help="Emit just the starter case")
        else:
            command.add_argument("input", help="Input JSON path or - for standard input")
        if name == "run":
            command.add_argument("--save", type=Path, help="Write regression to a new file")
    opts = parser.parse_args(argv)
    try:
        if opts.action == "mcp":
            asyncio.run(serve())
            return 0
        args = {}
        if opts.action != "discover":
            args["regression" if opts.action == "check" else "case"] = read(opts.input)
        result = asyncio.run(execute(opts.action, args))
        if opts.action == "discover" and opts.example:
            result = result["example"]
        if opts.action == "run" and opts.save:
            with opts.save.open("x", encoding="utf-8") as f:
                json.dump(result["regression"], f, indent=2)
                f.write("\n")
        print(json.dumps(result, indent=2))
        return {"pass": 0, "fail": 1, "inconclusive": 3}[result.get("verdict", "pass")]
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Runner error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
