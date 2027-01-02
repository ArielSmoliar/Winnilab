"""Exercise the installed MCP launcher using the SDK, outside the checkout."""
import asyncio
from datetime import timedelta
from importlib.metadata import version
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import mcp
import bring
import winnilab
import winnilab_mcp


async def verify():
    for module in (bring, winnilab, winnilab_mcp):
        assert Path(module.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
    assert version("winnilab") == "0.1.1"
    assert version("winnilab-bring") == "0.1.1"
    assert version("winnilab-mcp") == "0.1.1"
    assert version("mcp") == "1.30.0"
    executable = Path(sys.executable).parent / "winnilab-mcp"
    assert executable.is_file()
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        params = mcp.StdioServerParameters(command=str(executable), args=[], cwd=tmp)
        async with mcp.stdio_client(params) as (reader, writer):
            async with mcp.ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=20)) as session:
                await session.initialize()

                async def call(name, **args):
                    response = await session.call_tool(name, args)
                    assert not response.isError, response.content
                    return response.structuredContent

                listed = await session.list_tools()
                assert {tool.name for tool in listed.tools} == {"discover", "validate", "run", "save", "check"}
                case = (await call("discover"))["example"]
                invalid = await session.call_tool("save", {"case": case, "path": "ignored.json"})
                assert invalid.isError and not (folder / "ignored.json").exists()
                for policy, attempt, verdict, commits in (
                    ("retry", 1, "fail", 2),
                    ("recover", 1, "pass", 1),
                    ("recover", 2, "inconclusive", 1),
                ):
                    scenario = dict(case, policy=policy, attempt=attempt)
                    await call("validate", case=scenario)
                    report = await call("run", case=scenario)
                    assert report["verdict"] == verdict
                    assert report["fired"] is (attempt == 1)
                    assert len(report["ledger"]) == commits
                    assert report["state"] == {"camera": 4 - commits}
                    saved = await call("save", case=scenario)
                    assert saved == report["regression"]
                    assert await call("check", regression=saved) == report
                    tampered = dict(saved, digest="0" * 64)
                    invalid = await session.call_tool("check", {"regression": tampered})
                    assert invalid.isError
                    print(policy, attempt, verdict, commits)


if __name__ == "__main__":
    asyncio.run(verify())
