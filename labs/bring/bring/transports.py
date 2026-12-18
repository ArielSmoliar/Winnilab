"""Serve a single simulated inventory on loopback HTTP or local MCP stdio."""
import argparse
import asyncio
from contextlib import AsyncExitStack, asynccontextmanager
from datetime import timedelta
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from threading import Thread

from .inventory import Inventory
from .service import _Loopback, _unique_fields

SNAPSHOT = "winnilab://inventory/snapshot"
LOCAL = "127.0.0.1"


class _Handler(BaseHTTPRequestHandler):
    timeout = 2

    def log_message(self, *args):
        pass  # Do not log local request data.

    def respond(self, result, status=200):
        body = json.dumps(result).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        if self.headers.get_all("Host") != [f"{LOCAL}:{self.server.server_port}"] or "Origin" in self.headers:
            self.respond({"error": "Use the local service URL from Python"}, 403)
            return False
        return True

    def do_GET(self):
        if not self.local():
            return
        if self.path == "/tools":
            self.respond(self.server.inventory.tools())
        elif self.path == "/snapshot":
            self.respond(self.server.inventory.snapshot())
        else:
            self.respond({"error": "Use /tools or /snapshot"}, 404)

    def do_POST(self):
        if not self.local():
            return
        if not self.path.startswith("/tools/"):
            return self.respond({"error": "Use /tools/<name>"}, 404)
        if self.headers.get_content_type() != "application/json":
            return self.respond({"error": "Send application/json"}, 415)
        sizes = self.headers.get_all("Content-Length", [])
        if (len(sizes) != 1 or "Transfer-Encoding" in self.headers
                or not re.fullmatch("[0-9]{1,5}", sizes[0]) or not 0 < int(sizes[0]) <= 8192):
            return self.respond({"error": "Supply a JSON body up to 8192 bytes"}, 400)
        body = self.rfile.read(int(sizes[0]))
        try:
            if len(body) != int(sizes[0]):
                raise ValueError
            args = json.loads(body.decode("utf-8"), object_pairs_hook=_unique_fields)
        except (ValueError, RecursionError):
            return self.respond({"error": "Invalid JSON body"}, 400)
        try:
            reply = self.server.inventory.invoke(self.path.removeprefix("/tools/"), args)
        except ValueError as exc:
            return self.respond({"error": str(exc)}, 400)
        self.respond(reply)


def _http_server(inventory):
    server = _Loopback((LOCAL, 0), _Handler)
    server.inventory = inventory
    return server


class _Http:
    def __init__(self, port):
        self.port = port

    def _request(self, path, body=None):
        conn = HTTPConnection(LOCAL, self.port, timeout=5)
        try:
            conn.request("GET" if body is None else "POST", path, body, {"Content-Type": "application/json"})
            response = conn.getresponse()
            result = json.loads(response.read())
            if response.status != 200:
                raise ValueError(result["error"])
            return result
        finally:
            conn.close()

    async def tools(self):
        return await asyncio.to_thread(self._request, "/tools")

    async def invoke(self, name, args):
        if not isinstance(name, str) or not re.fullmatch("[a-zA-Z][a-zA-Z0-9_-]{0,63}", name):
            raise ValueError("Invalid tool name")
        return await asyncio.to_thread(self._request, "/tools/" + name, json.dumps(args))

    async def snapshot(self):
        return await asyncio.to_thread(self._request, "/snapshot")


def _mcp():
    try:
        import mcp
    except ImportError as exc:
        raise ValueError("For MCP install 'winnilab-bring[mcp]' from ./labs/bring") from exc
    return mcp


async def _serve_mcp(inventory, *, name="winnilab-inventory", resource=SNAPSHOT, title="Inventory snapshot"):
    mcp = _mcp()
    from mcp.server import Server
    from mcp.server.lowlevel.helper_types import ReadResourceContents

    server = Server(name)

    @server.list_tools()
    async def tools():
        return [mcp.Tool(**tool) for tool in inventory.tools()]

    @server.call_tool()
    async def invoke(name, arguments):
        return inventory.invoke(name, arguments)

    @server.list_resources()
    async def resources():
        return [mcp.Resource(uri=resource, name=title, mimeType="application/json")]

    @server.read_resource()
    async def read(uri):
        if str(uri) != resource:
            raise ValueError("Unknown snapshot resource")
        return [ReadResourceContents(json.dumps(inventory.snapshot()), "application/json")]

    async with mcp.stdio_server() as (reader, writer):
        await server.run(reader, writer, server.create_initialization_options())


class _Mcp:
    def __init__(self, session):
        self.session = session

    async def tools(self):
        response = await self.session.list_tools()
        return [dict(name=t.name, description=t.description, inputSchema=t.inputSchema) for t in response.tools]

    async def invoke(self, name, args):
        result = await self.session.call_tool(name, args)
        if result.isError:
            raise ValueError(result.content[0].text)
        if result.structuredContent is None:
            raise ValueError("The inventory returned no structured result")
        return result.structuredContent

    async def snapshot(self):
        result = await self.session.read_resource(SNAPSHOT)
        return json.loads(result.contents[0].text)


@asynccontextmanager
async def connect(transport, config, fault=None):
    """Run a fresh service. Use one session per trial, in a single async task."""
    inventory = Inventory(config, fault)  # Validate before opening a listener or child.
    if transport == "http":
        with _http_server(inventory) as server:
            thread = Thread(target=server.serve_forever, args=(0.01,), daemon=True)
            thread.start()
            try:
                yield _Http(server.server_port)
            finally:
                server.shutdown()
                thread.join()
    elif transport == "mcp":
        mcp = _mcp()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "service.json"
            path.write_text(json.dumps(config), encoding="utf-8")
            params = mcp.StdioServerParameters(
                command=sys.executable, cwd=folder,
                env={"PYTHONPATH": str(Path(__file__).resolve().parents[1])},
                args=["-m", "bring.transports", "mcp", str(path), "--fault", json.dumps(fault)],
            )
            # Close the SDK's AnyIO task groups without wrapping caller exceptions.
            stack = AsyncExitStack()
            try:
                reader, writer = await stack.enter_async_context(mcp.stdio_client(params))
                session = await stack.enter_async_context(
                    mcp.ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=20))
                )
                await session.initialize()
                yield _Mcp(session)
            finally:
                await stack.aclose()
    else:
        raise ValueError("Choose http or mcp")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("transport", choices=["http", "mcp"])
    parser.add_argument("config", type=Path)
    parser.add_argument("--fault", default="null", help="One fault as inline JSON")
    opts = parser.parse_args(argv)
    try:
        config = json.loads(opts.config.read_text(encoding="utf-8"), object_pairs_hook=_unique_fields)
        fault = json.loads(opts.fault, object_pairs_hook=_unique_fields)
        inventory = Inventory(config, fault)
        if opts.transport == "mcp":
            asyncio.run(_serve_mcp(inventory))
        else:
            with _http_server(inventory) as server:
                print(f"http://{LOCAL}:{server.server_port}", flush=True)
                server.serve_forever()
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
