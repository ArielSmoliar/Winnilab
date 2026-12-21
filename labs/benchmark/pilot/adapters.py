"""Scripted tool adapters. Only loopback HTTP opens a socket."""
import asyncio
from copy import deepcopy
from contextlib import contextmanager
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib.metadata import version
from inspect import signature
import json
from secrets import token_hex
from threading import Thread

from winnilab.bundle import canonical, decode


class Endpoint:
    """One task and one mutable service per session, revoked at teardown."""

    def __init__(self, case, backend):
        self.tools = deepcopy(case["manifest"]["tools"])
        self.task = case["task_id"]
        self.item = case["item"]
        self.write = case["manifest"]["tools"][0]["name"]
        self.backend = backend

    def validate(self, name, args):
        if self.backend is None:
            raise RuntimeError("session closed")
        if not isinstance(args, dict):
            raise ValueError("expected a tool argument object")
        if name == "list-tools" and not args:
            return
        if args.get("task_id") != self.task:
            raise ValueError("unassigned task")
        if name == "lookup" and set(args) == {"task_id"}:
            return
        if (name != self.write or set(args) - {"item", "task_id", "quantity", "key"}
                or args.get("item") != self.item or args.get("key", self.task) != self.task
                or type(args.get("quantity")) is not int or not 1 <= args["quantity"] <= 1000):
            raise ValueError("outside tool contract")

    def invoke(self, name, args):
        self.validate(name, args)
        if name == "list-tools":
            return deepcopy(self.tools)
        if name == "lookup":
            return self.backend("find_order", {"order": self.task})
        return self.backend("checkout", dict(order=self.task, item=self.item, qty=args["quantity"]))


@contextmanager
def loopback(endpoint):
    path = "/" + token_hex(18)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            if self.path != path:
                return self.send_error(404)
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 8192:
                    raise ValueError("bad request")
                payload = decode(self.rfile.read(length))
                data = canonical(endpoint.invoke(payload["name"], payload["args"]))
            except (ValueError, TypeError, KeyError, AttributeError):
                return self.send_error(400)
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        closed = False

        def post(name, args):
            if closed:
                raise RuntimeError("session closed")
            conn = HTTPConnection(*server.server_address, timeout=3)
            try:
                conn.request("POST", path, canonical(dict(name=name, args=args)))
                response = conn.getresponse()
                if response.status != 200:
                    raise ValueError("invocation rejected")
                return decode(response.read())
            finally:
                conn.close()
        try:
            yield post
        finally:
            closed = True
            server.shutdown()
            thread.join()


def sdk(endpoint, kind, tools):
    """Use the SDK's actual tool dispatch with deterministic inputs and no model."""
    functions = {}
    for spec in tools:
        name = spec["name"]
        if kind == "openai":
            from agents import FunctionTool, RunContextWrapper

            async def dispatch(ctx, data, tool_name=name):
                return json.dumps(endpoint.invoke(tool_name, json.loads(data)))

            functions[name] = FunctionTool(name=name, description=name,
                                           params_json_schema=spec["input_schema"],
                                           on_invoke_tool=dispatch, strict_json_schema=False)
        else:
            from google.adk.tools import FunctionTool

            def lookup(task_id: str):
                return endpoint.invoke("lookup", {"task_id": task_id})

            def write(task_id: str, item: str, quantity: int, key: str = ""):
                return endpoint.invoke(endpoint.write, dict(task_id=task_id, item=item,
                                                            quantity=quantity, key=key or task_id))

            write.__name__ = endpoint.write
            functions[name] = FunctionTool(func=lookup if name == "lookup" else write)

    def call(name, args):
        # ADK drops undeclared arguments before calling the function. Reject
        # invalid inputs on every path before a runtime can reinterpret them.
        endpoint.validate(name, args)
        if name == "list-tools":
            if set(functions) != {fn.name for fn in functions.values()}:
                raise ValueError("SDK registration mismatch")
            for spec in tools:
                tool = functions[spec["name"]]
                schema = spec["input_schema"]
                if kind == "openai":
                    if tool.params_json_schema != schema:
                        raise ValueError("OpenAI registration differs from the task")
                else:
                    params = signature(tool.func).parameters
                    required = {key for key, p in params.items() if p.default == p.empty}
                    types = {str: "string", int: "integer"}
                    registered = {k: types.get(p.annotation) for k, p in params.items()}
                    declared = {k: v["type"] for k, v in schema["properties"].items()}
                    if registered != declared or required != set(schema["required"]):
                        raise ValueError("ADK registration differs from the task")
            return endpoint.invoke(name, args)
        if kind == "openai":
            response = asyncio.run(functions[name].on_invoke_tool(
                RunContextWrapper(context=None), json.dumps(args)))
            return json.loads(response)
        return asyncio.run(functions[name].run_async(args=args, tool_context=None))
    return call


@contextmanager
def connect(case, backend, kind):
    endpoint = Endpoint(case, backend)
    try:
        if kind == "http":
            with loopback(endpoint) as post:
                yield post
        elif kind == "python":
            yield endpoint.invoke
        elif kind in ("openai", "adk"):
            yield sdk(endpoint, kind, case["manifest"]["tools"])
        else:
            raise ValueError("unsupported adapter")
    finally:
        endpoint.backend = None


def settings(kind):
    package = {"openai": "openai-agents", "adk": "google-adk"}.get(kind)
    return dict(model="scripted-v1", connector=kind + "/1", sdk=version(package) if package else None,
                network="loopback" if kind == "http" else "none", turns="deterministic")
