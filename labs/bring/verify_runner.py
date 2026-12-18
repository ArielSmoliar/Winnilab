"""Reproduce the coding-agent workflow through MCP stdio and the human CLI."""
import argparse
import asyncio
from datetime import timedelta
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import mcp

from bring import runner

HERE = Path(__file__).resolve().parent
DEMO = HERE.parents[1] / "docs/demos/m121.json"


def cli(*args, data=None, expected=0):
    process = subprocess.run(
        [sys.executable, "-m", "bring.runner", *args],
        input=json.dumps(data), capture_output=True, text=True, timeout=20,
    )
    assert process.returncode == expected, (process.stdout, process.stderr)
    return json.loads(process.stdout)


async def verify(session, folder):
    async def call(name, **params):
        answer = await session.call_tool(name, params)
        assert not answer.isError, answer.content
        return answer.structuredContent

    tools = await session.list_tools()
    discovery = await call("discover")
    assert discovery == cli("discover")
    assert {tool.name for tool in tools.tools} == discovery["tools"].keys()
    case = discovery["example"]
    assert case == cli("discover", "--example")
    assert case["service"] == json.loads((HERE / "services/camera.json").read_text())
    invalid = await session.call_tool("save", {"case": case, "path": "ignored.json"})
    assert invalid.isError and not (folder / "ignored.json").exists()

    data = {}
    for label, policy, attempt, verdict, code, commits in (
        ("failure", "retry", 1, "fail", 1, 2),
        ("fixed", "recover", 1, "pass", 0, 1),
        ("untriggered", "recover", 2, "inconclusive", 3, 1),
    ):
        scenario = dict(case, policy=policy, attempt=attempt)
        assert await call("validate", case=scenario) == cli("validate", "-", data=scenario)
        report = await call("run", case=scenario)
        assert report["verdict"] == verdict
        assert report["fired"] is (attempt == 1)
        assert len(report["ledger"]) == commits
        assert report["state"] == {"camera": 4 - commits}
        events = report["events"]
        assert [e["id"] for e in events] == [f"E-{i+1}" for i in range(len(events))]
        assert [e["id"] for e in events if e["kind"] == "lost_reply"] == (["E-3"] if attempt == 1 else [])
        saved = await call("save", case=scenario)
        assert saved == report["regression"]
        # Client persistence. MCP has no path argument and does not write the file.
        path = folder / f"{label}.json"
        path.write_text(json.dumps(saved))
        assert cli("check", path, expected=code) == report
        other = folder / f"cli-{label}.json"
        assert cli("run", "-", "--save", other, data=scenario, expected=code) == report
        assert await call("check", regression=json.loads(other.read_text())) == report
        data[label] = report
        print(label, verdict, "· CLI and MCP reports and saved regressions match")
    return data


async def evidence():
    with TemporaryDirectory() as folder:
        params = mcp.StdioServerParameters(
            command=sys.executable, args=["-m", "bring.runner", "mcp"], cwd=folder,
            env={"PYTHONPATH": str(Path(runner.__file__).resolve().parents[1])},
        )
        async with mcp.stdio_client(params) as (reader, writer):
            async with mcp.ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=20)) as session:
                await session.initialize()
                return await verify(session, Path(folder))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Refresh the reviewed demo evidence")
    opts = parser.parse_args()
    payload = json.dumps(asyncio.run(evidence()), indent=2, sort_keys=True) + "\n"
    if opts.write:
        DEMO.write_text(payload, encoding="utf-8")
    elif DEMO.read_bytes() != payload.encode():
        raise SystemExit("m121.json differs from local results. Review before using --write.")
