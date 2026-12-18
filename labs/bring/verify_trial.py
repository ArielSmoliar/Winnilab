"""Test the private camera trial through an actual MCP client and two subprocesses."""
import asyncio
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import mcp


async def verify():
    with TemporaryDirectory() as folder:
        for condition in ("normal", "lost_reply"):
            script = Path(__file__).resolve().with_name("record_trial.py")
            server = mcp.StdioServerParameters(command=sys.executable,
                                               args=[str(script), condition, folder])
            async with mcp.stdio_client(server) as streams, mcp.ClientSession(*streams) as client:
                await client.initialize()
                assert {t.name for t in (await client.list_tools()).tools} == {"checkout", "find_order"}
                assert not list(Path(folder).glob(condition + "-*.jsonl"))
                result = await client.call_tool("checkout", dict(order="kit-42", item="camera", qty=1))
                if condition == "lost_reply":
                    assert result.structuredContent == {"status": "timeout"}
                    result = await client.call_tool("find_order", dict(order="kit-42"))
                assert result.structuredContent == {"receipt": "R-1", "available": 3}
                path, = Path(folder).glob(condition + "-*.jsonl")
                rows = [json.loads(row) for row in path.read_text().splitlines()]
                assert len(rows) == (2 if condition == "lost_reply" else 1)
                assert rows[-1]["service"]["fired"] == (condition == "lost_reply")
                assert len(rows[-1]["service"]["ledger"]) == 1
                assert rows[-1]["service"]["state"] == {"camera": 3}
                assert rows[-1]["reply"] == result.structuredContent
                print(condition, len(rows), "recorded calls, one camera checked out")


if __name__ == "__main__":
    asyncio.run(verify())
