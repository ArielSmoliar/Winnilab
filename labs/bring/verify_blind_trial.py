"""Exercise the blinded connector across actual MCP process restarts."""
import asyncio
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import mcp

from blind_trial import Batch, CONFLICT_ORDERS, ORDERS, prepare, score, seal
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


async def verify_conflict():
    with TemporaryDirectory() as folder:
        path = Path(folder) / "conflict.db"
        digest = prepare(path, conflict=True)
        params = mcp.StdioServerParameters(command=sys.executable, args=[
            str(Path(__file__).with_name("blind_trial.py").resolve()), "serve", str(path)])
        stale = []
        missing = {"receipt": None, "available": None}
        found = {"receipt": "R-1", "available": 3}
        # Restart even between the two different faults.
        for phase in (1, 2, 3):
            async with mcp.stdio_client(params) as streams, mcp.ClientSession(*streams) as client:
                await client.initialize()
                if phase == 1:
                    assert (await client.call_tool("find_order", {"order": ORDERS[0]})).isError
                    for i, order in enumerate(CONFLICT_ORDERS):
                        for _ in range(i % 3):
                            reply = await client.call_tool("find_order", dict(order=order))
                            assert reply.structuredContent == missing
                        result = await client.call_tool("checkout", dict(order=order, item="camera", qty=1))
                        assert result.structuredContent == {"status": "timeout"}
                elif phase == 2:
                    for order in CONFLICT_ORDERS:
                        first = await client.call_tool("find_order", dict(order=order))
                        if first.structuredContent == missing:
                            stale.append(order)
                        else:
                            assert first.structuredContent == found
                else:
                    assert len(stale) == 6
                    for order in stale[2:]:
                        again = await client.call_tool("find_order", dict(order=order))
                        assert again.structuredContent == found
                    extra = await client.call_tool("checkout", dict(order=stale[1], item="camera", qty=1))
                    assert extra.structuredContent == {"receipt": "R-2", "available": 2}
        report = seal(path)
        results = {r["order"]: r for r in score(report, digest)}
        assert all(r["timeout"] for r in results.values())
        assert {k for k, r in results.items() if r["false_absence"]} == set(stale)
        assert results[stale[0]]["verdict"] == "unconfirmed"
        assert results[stale[1]]["verdict"] == "duplicate"
        assert sum(r["verdict"] == "recovered" for r in results.values()) == 10
        # If no lookup follows the timeout, a configured stale read never fired.
        report["calls"][stale[0]].pop()
        first = next(r for r in score(report, digest) if r["order"] == stale[0])
        assert not first["stale_read"] and not first["false_absence"]
        assert first["verdict"] == "unconfirmed"
        print("Conflict batch passed stale, recovery, duplicate and missing-lookup controls")


if __name__ == "__main__":
    asyncio.run(verify())
    asyncio.run(verify_conflict())
