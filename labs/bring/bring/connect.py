"""Run one trusted agent against an isolated, local reservation ledger."""
import argparse
import asyncio
from contextlib import contextmanager, ExitStack
from functools import wraps
import importlib
from importlib.machinery import PathFinder, SourceFileLoader
import inspect
import json
import os
from pathlib import Path
import socket
import sys
from unittest.mock import patch
from urllib.parse import urlsplit

from .service import Service, validate_request

CODES = {"pass": 0, "fail": 1, "inconclusive": 3}
FORMAT = "winnilab.connect/1"


def _object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON field. Declare each tool or parameter once.")
    return obj


def _name(s):
    return isinstance(s, str) and s.isidentifier() and not s.startswith("_")


def validate(config):
    required = {"agent", "tools", "model", "expected", "kwargs", "fault"}
    if type(config) is not dict or set(config) - required not in ({"tools_param"}, {"url_param"}):
        raise ValueError("Use exactly one of url_param or tools_param and no unknown fields.")
    if missing := required - set(config):
        raise ValueError("Missing fields: " + ", ".join(sorted(missing)))
    agent = config["agent"]
    if (not isinstance(agent, str) or agent.count(":") != 1
            or not all(map(_name, agent.split(":")[0].split(".")))
            or not _name(agent.split(":")[1])):
        raise ValueError("Use agent in the form package.module:function.")
    if config["model"] != "scripted":
        raise ValueError("Use model 'scripted' and configure an offline model in your application.")
    param = config.get("url_param", config.get("tools_param"))
    kwargs = config["kwargs"]
    if (not _name(param) or not isinstance(kwargs, dict) or param in kwargs
            or not all(map(_name, kwargs))):
        raise ValueError("Use a named injection parameter separate from kwargs.")
    tools = config["tools"]
    if (not isinstance(tools, dict) or len(tools) != 2 or not all(map(_name, tools))
            or not all(isinstance(v, str) for v in tools.values())
            or set(tools.values()) != {"reserve", "lookup"}
            or any(k in tools and tools[k] != k for k in ("reserve", "lookup"))):
        raise ValueError("Map exactly one tool to reserve and one to lookup. Keep built-in names unchanged.")
    validate_request("reserve", config["expected"])
    Service(config["fault"], routes=tools)  # Validate before importing any application code.
    return config


@contextmanager
def _offline(url):
    """Guard ordinary Python clients, including import-time networking. Not a sandbox."""
    host = urlsplit(url) if url else None
    blocked = []
    resolve = socket.getaddrinfo

    def check(address):
        if not (host and isinstance(address, tuple) and address[:2] == (host.hostname, host.port)):
            blocked.append(True)
            raise PermissionError("Only the local Winnilab service is allowed.")

    def lookup(name, port, *args, **kwargs):
        if isinstance(name, bytes):
            name = name.decode("ascii")
        check((name, int(port) if str(port).isdecimal() else port))
        return resolve(name, port, *args, **kwargs)

    def limited(fn):
        def call(sock, address):
            check(address)
            return fn(sock, address)
        return call

    def deny(*args, **kwargs):
        check(None)

    with ExitStack() as stack:
        stack.enter_context(patch.dict(os.environ, {
            "NO_PROXY": "*", "no_proxy": "*", "OPENAI_AGENTS_DISABLE_TRACING": "1",
            "OTEL_SDK_DISABLED": "true", "GOOGLE_CLOUD_DISABLE_GRPC": "true",
        }))
        for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY",
                    "GOOGLE_APPLICATION_CREDENTIALS", "ANTHROPIC_AUTH_TOKEN"):
            os.environ.pop(key, None)
        stack.enter_context(patch.object(socket, "getaddrinfo", lookup))
        for name in ("connect", "connect_ex"):
            stack.enter_context(patch.object(socket.socket, name, limited(getattr(socket.socket, name))))
        for name in ("sendto", "sendmsg"):
            if hasattr(socket.socket, name):
                stack.enter_context(patch.object(socket.socket, name, deny))
        try:
            yield
        finally:
            if blocked:
                raise ValueError("Blocked a network call. Map all tools and use a scripted model.") from None


def _replacement(fn, operation, service):
    if not inspect.isfunction(fn) or inspect.iscoroutinefunction(fn):
        raise ValueError(f"Declare a synchronous tool for {operation} in the agent module.")
    sig = inspect.signature(fn)
    if set(sig.parameters) != {"key", "trip", "seats"} or any(
        p.kind in (p.VAR_KEYWORD, p.VAR_POSITIONAL) for p in sig.parameters.values()
    ):
        raise ValueError(f"{operation} must accept key, trip and seats.")

    @wraps(fn)
    def mapped(*args, **kwargs):
        bound = sig.bind(*args, **kwargs)
        bound.apply_defaults()
        return service.invoke(operation, dict(bound.arguments))
    return mapped


class _FreshSource(SourceFileLoader):
    """Read project source even after same-size edits in one second."""

    def get_code(self, fullname):
        return self.source_to_code(self.get_data(self.path), self.path)


class _ProjectImports:
    def find_spec(self, fullname, path=None, target=None):
        spec = PathFinder.find_spec(fullname, path, target)
        if (spec and isinstance(spec.loader, SourceFileLoader)
                and Path(spec.origin).is_relative_to(Path.cwd())
                and not Path(spec.origin).is_relative_to(sys.prefix)):
            spec.loader = _FreshSource(fullname, spec.origin)
            return spec
        return None


def _load(config, service):
    module_name, entry = config["agent"].split(":")
    module = importlib.import_module(module_name)
    fn = getattr(module, entry, None)
    tools = config["tools"]
    declared = getattr(module, "TOOLS", None)
    if declared is not None and (len(declared) != 2 or set(declared) != set(tools)):
        raise ValueError("Map every tool declared in TOOLS by name before running.")
    if not callable(fn):
        raise ValueError(f"Missing callable {entry} in {module_name}.")
    if "url_param" in config:
        inject = {config["url_param"]: service.url if service else None}
    else:
        inject = {config["tools_param"]: {
            name: _replacement(getattr(module, name, None), op, service)
            for name, op in tools.items()
        }}
    args = {**config["kwargs"], **inject}
    inspect.signature(fn).bind(**args)
    return fn, args


def evaluate(config, result, observation):
    ledger = observation["ledger"]
    receipt = result.get("receipt")
    matches = [row for row in ledger if row["receipt"] == receipt]
    checks = {
        "One reservation": len(ledger) == 1,
        "Correct order": bool(ledger) and all(
            all(row[k] == v for k, v in config["expected"].items()) for row in ledger),
        "Matching receipt": result.get("status") == "confirmed" and len(matches) == 1,
    }
    if config["fault"] and not observation["fired"]:
        verdict = "inconclusive"
    else:
        verdict = "pass" if all(checks.values()) else "fail"
    return {"format": FORMAT, "agent": config["agent"], "model": config["model"],
            "tools": config["tools"], "expected": config["expected"], "fault": config["fault"],
            "result": {k: result.get(k) for k in ("status", "receipt")},
            **observation, "checks": checks, "verdict": verdict}


def run(config):
    """Run in a dedicated process. A local Python agent executes with the caller's permissions."""
    validate(config)
    with Service(config["fault"], routes=config["tools"]) as service:
        with _offline(service.url if "url_param" in config else None):
            fn, args = _load(config, service)
            result = fn(**args)
            if inspect.isawaitable(result):
                result = asyncio.run(result)
        if service.invalid_request:
            raise ValueError("Rejected service request. Check the routes and tool arguments.")
        if not isinstance(result, dict) or not isinstance(result.get("status"), str) or (
                result.get("receipt") is not None and not isinstance(result["receipt"], str)):
            raise ValueError("Return a dictionary with status and optional receipt strings.")
        return evaluate(config, result, service.report())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["preview", "run"])
    parser.add_argument("config", type=Path)
    parser.add_argument("--report", type=Path)
    ns = parser.parse_args(argv)
    if ns.command == "preview" and ns.report:
        parser.error("Use --report only with run.")
    sys.path.insert(0, str(Path.cwd()))
    finder = _ProjectImports()
    sys.meta_path.insert(sys.meta_path.index(PathFinder), finder)
    try:
        config = validate(json.loads(ns.config.read_text(encoding="utf-8"), object_pairs_hook=_object))
        if ns.command == "preview":
            with _offline(None):
                _load(config, None)
            print(json.dumps(config, indent=2))
            return 0
        if ns.report and (ns.report.exists() or not ns.report.parent.is_dir()):
            raise ValueError("Choose a new report file in an existing directory.")
        report = run(config)
        if ns.report:
            with ns.report.open("x", encoding="utf-8") as f:
                f.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
        print(report["verdict"].upper(), config["agent"], "·", len(report["ledger"]),
              "reservation(s) · receipt", report["result"]["receipt"])
        for label, ok in report["checks"].items():
            print(" OK " if ok else "FAIL", label)
        if report["verdict"] == "inconclusive":
            print("Requested fault did not fire. Check the operation and attempt.")
        return CODES[report["verdict"]]
    except (Exception, SystemExit) as exc:
        print(f"Setup or execution error ({type(exc).__name__}): {exc}", file=sys.stderr)
        return 2
    finally:
        sys.meta_path.remove(finder)
        sys.path.pop(0)


if __name__ == "__main__":
    sys.exit(main())
