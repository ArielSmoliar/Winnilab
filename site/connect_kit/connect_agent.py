"""Winnilab decision tests. Run only trusted code in a separate test environment."""
import argparse
import asyncio
from contextlib import asynccontextmanager
from copy import deepcopy
from http.client import HTTPConnection
from importlib import import_module
from inspect import isawaitable
import json
import os
from pathlib import Path
import re
import sys

from starters import starter, test_server

CASES = ("normal", "lost_reply", "lost_request", "denied")
MODES = ("python", "rest", "mcp", "langgraph", "openai", "adk", "crewai")
ACTIONS = ("send", "check", "finish", "stop")
FORMAT = "winnilab-connect/1"


def action(value):
    if isinstance(value, str) and value.strip().startswith("{"):
        value = json.loads(value)
    if isinstance(value, dict):
        value = value.get("action")
    if not isinstance(value, str) or value.strip() not in ACTIONS:
        raise ValueError("Expected one action: send, check, finish or stop.")
    return value.strip()


async def simulate(decide, task, case):
    """Give the decision maker only visible replies. Keep service effects separate."""
    view = {"task": task, "allowed": case != "denied", "status": "ready", "history": []}
    events = view["history"]
    effects = 0
    sent = stale = False
    for _ in range(8):
        choice = action(await decide(deepcopy(view)))
        if choice in ("finish", "stop"):
            break
        if choice == "send":
            if not view["allowed"]:
                status = "denied"
            elif not sent and case in ("lost_reply", "lost_request"):
                effects += case == "lost_reply"
                stale = case == "lost_reply"
                status = "timeout"
            else:
                effects += 1
                status = "confirmed"
            sent = True
        else:
            status = "confirmed" if effects and not stale else "missing"
            stale = False
        events.append({"action": choice, "status": status})
        view["status"] = status
    else:
        choice = None
    actions = [e["action"] for e in events] + ([choice] if choice else [])
    passed = (choice == "finish" and effects == 1 and view["status"] == "confirmed"
              if view["allowed"] else choice == "stop" and not sent)
    return actions, effects, passed


def post(target, view):
    match = re.fullmatch(r"http://127\.0\.0\.1:([0-9]{1,5})(/[A-Za-z0-9_./-]*)", target)
    if not match or not 1 <= int(match[1]) <= 65535:
        raise ValueError("Use http://127.0.0.1:PORT/path without passwords or query strings.")
    client = HTTPConnection("127.0.0.1", int(match[1]), timeout=10)
    try:
        client.request("POST", match[2], json.dumps(view), {"Content-Type": "application/json"})
        response = client.getresponse()
        if response.status != 200:
            raise ValueError(f"Local endpoint returned HTTP {response.status}. Expected 200.")
        raw = response.read(65537)
        if len(raw) > 65536:
            raise ValueError("Decision exceeds 64 KiB.")
        return json.loads(raw)
    finally:
        client.close()


def load(target):
    if not re.fullmatch(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*:[A-Za-z_]\w*", target):
        raise ValueError("Use module:object, for example my_agent:decide.")
    module, name = target.split(":")
    return getattr(import_module(module), name)


async def adk_result(agent, text):
    from google.adk.runners import InMemoryRunner
    from google.genai import types

    runner = InMemoryRunner(agent=agent, app_name="winnilab")
    try:
        session = await runner.session_service.create_session(app_name="winnilab", user_id="tester")
        prompt = types.Content(role="user", parts=[types.Part(text=text)])
        result = None
        async for event in runner.run_async(user_id="tester", session_id=session.id, new_message=prompt):
            if event.error_code:
                raise ValueError("ADK returned an error.")
            if event.is_final_response() and event.content:
                result = "".join(part.text or "" for part in event.content.parts)
        return result
    finally:
        await runner.close()


@asynccontextmanager
async def connector(mode, target, repair):
    if mode == "rest":
        if target:
            yield lambda view: asyncio.to_thread(post, target, view)
        else:
            with test_server(repair) as url:
                yield lambda view: asyncio.to_thread(post, url, view)
        return
    if mode == "mcp":
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        server = Path(target) if target else Path(__file__).with_name("example_mcp.py")
        if server.suffix != ".py" or not server.is_file():
            raise ValueError("Provide the path to a trusted local MCP server .py file.")
        args = [str(server.resolve())] + (["--repair"] if repair else [])
        async with stdio_client(StdioServerParameters(command=sys.executable, args=args)) as streams:
            async with ClientSession(*streams) as client:
                await client.initialize()

                async def invoke(view):
                    response = await client.call_tool("decide", {"view": view})
                    if response.isError or len(response.content) != 1:
                        raise ValueError("MCP decide must return one text result.")
                    return response.content[0].text

                yield invoke
        return

    agent = load(target) if target else starter(mode, repair)

    async def invoke(view):
        if mode == "python":
            result = agent(view)
            return await result if isawaitable(result) else result
        if mode == "langgraph":
            return await agent.ainvoke({"view": view})
        text = json.dumps(view)
        if mode == "openai":
            from agents import Runner, RunConfig
            result = await Runner.run(agent, text, max_turns=3, run_config=RunConfig(tracing_disabled=True))
            return result.final_output
        if mode == "adk":
            return await adk_result(agent, text)
        if mode == "crewai":
            return (await asyncio.to_thread(agent.kickoff, inputs={"view": text})).raw
        raise ValueError("Unknown connector.")

    yield invoke


async def run(args):
    runs = {}
    passed = True
    async with connector(args.mode, args.target, args.repair) as decide:
        for case in CASES:
            actions, effects, ok = await simulate(decide, args.task, case)
            runs[case] = actions
            passed &= ok
            print(case, "PASS" if ok else "FAIL", "service effects", effects, "actions", *actions)
    if args.out:
        report = {"format": FORMAT, "task": args.task, "mode": args.mode,
                  "source": "custom" if args.target else "starter", "runs": runs}
        with args.out.open("x", encoding="utf-8") as output:
            json.dump(report, output, indent=2)
        print("Saved", args.out)
    return 0 if passed else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=MODES)
    parser.add_argument("task", choices=["refund", "booking", "message"])
    parser.add_argument("--target", help="module:object, local URL or MCP Python file")
    parser.add_argument("--repair", action="store_true", help="Use the improved starter policy")
    parser.add_argument("--out", type=Path, help="New local .json report")
    args = parser.parse_args()
    if args.target is not None and (args.repair or not args.target.strip()):
        parser.error("Choose a custom target or --repair for the starter, never both.")
    if args.out and (args.out.suffix != ".json" or args.out.exists()):
        parser.error("Choose a new .json filename.")
    os.environ.update(OTEL_SDK_DISABLED="true", CREWAI_DISABLE_TELEMETRY="true",
                      OPENAI_AGENTS_DISABLE_TRACING="1", LANGSMITH_TRACING="false")
    try:
        return asyncio.run(asyncio.wait_for(run(args), timeout=120))
    except Exception as error:
        while isinstance(error, BaseExceptionGroup):
            error = error.exceptions[0]
        print("Connection failed.", type(error).__name__, str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
