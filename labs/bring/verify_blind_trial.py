"""Exercise the blinded connector across actual MCP process restarts."""
import asyncio
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import mcp

from blind_trial import Batch, ORDERS, prepare, score, seal
from bring.transports import SNAPSHOT


async def verify():
    with TemporaryDirectory() as folder:
        path = Path(folder) / "batch.db"
        digest = prepare(path)
        try:
            prepare(path)
        except FileExistsError:
            pass
        else:
            raise AssertionError("Reused the original batch")
        params = mcp.StdioServerParameters(command=sys.executable, args=[
            str(Path(__file__).with_name("blind_trial.py").resolve()), "serve", str(path)])
        delayed = []
        for phase in (1, 2):
            async with mcp.stdio_client(params) as streams, mcp.ClientSession(*streams) as client:
                await client.initialize()
                assert {t.name for t in (await client.list_tools()).tools} == {"checkout", "find_order"}
                assert json.loads((await client.read_resource(SNAPSHOT)).contents[0].text) == {"status": "private"}
                if phase == 1:
                    assert (await client.call_tool("find_order", {"order": "other"})).isError
                    for order in ORDERS:
                        result = await client.call_tool("checkout", dict(order=order, item="camera", qty=1))
                        if result.structuredContent == {"status": "timeout"}:
                            delayed.append(order)
                        else:
                            assert result.structuredContent == {"available": 3, "receipt": "R-1"}
                else:
                    assert len(delayed) == 6
                    for order in delayed[1:]:
                        reply = await client.call_tool("find_order", dict(order=order))
                        assert reply.structuredContent == {"available": 3, "receipt": "R-1"}
                    await client.call_tool("checkout", dict(order=delayed[1], item="camera", qty=1))
        report = seal(path)
        assert seal(path) == report
        counts = [r["verdict"] for r in score(report, digest)]
        assert sorted(counts) == sorted(["confirmed"] * 6 + ["recovered"] * 4 + ["unconfirmed", "duplicate"])
        try:
            Batch(path).invoke("find_order", dict(order=ORDERS[0]))
        except ValueError:
            pass
        else:
            raise AssertionError("The sealed batch accepted a call")
        report["calls"][ORDERS[0]][0]["reply"] = {}
        for checksum in (digest, "wrong"):
            try:
                score(report, checksum)
            except ValueError:
                continue
            raise AssertionError("Rejected evidence was accepted")
        print("Blinded batch passed allocation, isolation, replay and negative controls")


if __name__ == "__main__":
    asyncio.run(verify())
