"""Run against sockets and MCP subprocesses, with no network service dependencies."""
import asyncio
from http.client import HTTPConnection
from importlib.util import find_spec
import json
from pathlib import Path
import sys

import pytest

from bring.inventory import Inventory
from bring.transports import LOCAL, SNAPSHOT, connect, main

SERVICES = Path(__file__).resolve().parents[1] / "services"
CAMERA = json.loads((SERVICES / "camera.json").read_text())
ORDER = {"order": "kit-42", "item": "camera", "qty": 1}
FIND = {"order": "kit-42"}
MCP = pytest.mark.skipif(find_spec("mcp") is None, reason="requires the mcp extra")
BOTH = pytest.mark.parametrize("transport", ["http", pytest.param("mcp", marks=MCP)])


@BOTH
@pytest.mark.parametrize("fault", [
    None,
    dict(kind="lost_reply", operation="checkout", attempt=1),
    dict(kind="stale_read", operation="find_order", attempt=1),
])
def test_wire_matches_inventory(transport, fault):
    async def trial():
        expected = Inventory(CAMERA, fault)
        async with connect(transport, CAMERA, fault) as client:
            assert await client.tools() == expected.tools()
            assert await client.snapshot() == expected.snapshot()
            for name, args in [("checkout", ORDER), ("find_order", FIND), ("find_order", FIND)]:
                assert await client.invoke(name, args) == expected.invoke(name, args)
            report = await client.snapshot()
            assert report == expected.snapshot()
            assert report["fired"] == bool(fault)
            assert len(report["ledger"]) == 1
            assert report["state"] == {"camera": 3}

    asyncio.run(trial())


@BOTH
def test_invalid_calls_do_not_consume_a_fault(transport):
    async def trial():
        fault = dict(kind="lost_reply", operation="checkout", attempt=1)
        async with connect(transport, CAMERA, fault) as client:
            for name, args in [("unknown", ORDER), ("checkout", FIND),
                               ("checkout", ORDER | {"qty": True}), ("checkout", ORDER | {"qty": 1.0}),
                               ("find_order", {"order": ""}), ("checkout", ORDER | {"url": LOCAL})]:
                with pytest.raises(ValueError):
                    await client.invoke(name, args)
            assert not (await client.snapshot())["events"]
            assert await client.invoke("checkout", ORDER) == {"status": "timeout"}
            assert (await client.snapshot())["fired"]
            assert (await client.invoke("find_order", FIND))["receipt"] == "R-1"

    asyncio.run(trial())


@BOTH
def test_custom_tool_and_reply_fields(transport):
    async def trial():
        config = json.loads((SERVICES / "library.json").read_text())
        async with connect(transport, config) as client:
            assert await client.tools() == Inventory(config).tools()
            args = {"title": "atlas", "ticket": "試験", "copies": 2}
            assert await client.invoke("borrow", args) == {"loan": "R-1", "copies_left": 6}
            assert await client.invoke("return_books", args) == {
                "transaction": "R-2", "result": "committed", "shelf_count": 8,
            }
            assert await client.invoke("by_ticket", {"ticket": "試験"}) == {"loan": "R-2", "copies_left": 8}
            assert (await client.snapshot())["state"] == config["state"]

    asyncio.run(trial())


@BOTH
def test_client_error_survives_session_shutdown(transport):
    async def trial():
        async with connect(transport, CAMERA) as client:
            await client.invoke("checkout", {})

    with pytest.raises(ValueError):
        asyncio.run(trial())


def test_http_rejects_foreign_requests_and_ambiguous_bodies(monkeypatch):
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")
    monkeypatch.setenv("NO_PROXY", "")

    async def trial():
        async with connect("http", CAMERA) as client:
            for method, path, headers, body, code in (
                ("GET", "/snapshot", {"Host": "example.org"}, None, 403),
                ("GET", "/tools", {"Origin": "null"}, None, 403),
                ("GET", "/tools/checkout", {}, None, 404),
                ("POST", "/checkout", {}, json.dumps(ORDER), 404),
                ("POST", "/tools/checkout", {"Origin": "null"}, json.dumps(ORDER), 403),
                ("POST", "/tools/checkout", {"Host": "example.org"}, json.dumps(ORDER), 403),
                ("POST", "/tools/checkout", {"Content-Type": "text/plain"}, json.dumps(ORDER), 415),
                ("POST", "/tools/checkout", {"Transfer-Encoding": "chunked"}, "{}", 400),
                ("POST", "/tools/checkout", {}, '{"qty":1,"qty":2,"order":"o","item":"camera"}', 400),
                ("POST", "/tools/checkout", {}, b"\xff", 400),
                ("POST", "/tools/checkout", {}, " " * 8193, 400),
            ):
                conn = HTTPConnection(LOCAL, client.port, timeout=3)
                try:
                    conn.request(method, path, body, {"Content-Type": "application/json"} | headers)
                    assert conn.getresponse().status == code
                finally:
                    conn.close()
            assert not (await client.snapshot())["events"]
            assert (await client.invoke("checkout", ORDER))["receipt"] == "R-1"

    asyncio.run(trial())


@MCP
def test_official_client_discovers_read_only_resource():
    import mcp

    async def trial():
        params = mcp.StdioServerParameters(
            command=sys.executable, args=["-m", "bring.transports", "mcp", str(SERVICES / "camera.json")],
            env={"PYTHONPATH": str(SERVICES.parent)},
        )
        async with mcp.stdio_client(params) as streams, mcp.ClientSession(*streams) as client:
            await client.initialize()
            assert [r.name for r in (await client.list_tools()).tools] == ["checkout", "find_order"]
            assert [str(r.uri) for r in (await client.list_resources()).resources] == [SNAPSHOT]
            assert (await client.call_tool("checkout", ORDER)).structuredContent["receipt"] == "R-1"
            with pytest.raises(mcp.McpError):
                await client.read_resource("file:///inventory")
            report = await client.read_resource(SNAPSHOT)
            assert report.contents[0].mimeType == "application/json"
            assert json.loads(report.contents[0].text)["state"] == {"camera": 3}

    asyncio.run(trial())


def test_rejects_invalid_service_before_opening_transport(tmp_path, capsys):
    invalid = tmp_path / "bad.json"
    invalid.write_text('{"state":{}, "state":{}}')
    for args in [["mcp", str(invalid)], ["http", str(SERVICES / "camera.json"), "--fault", "[]"],
                 ["ftp", str(SERVICES / "camera.json")]]:
        with pytest.raises(SystemExit) as error:
            main(args)
        assert error.value.code == 2
        assert not capsys.readouterr().out
