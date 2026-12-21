"""Run one trusted agent against an isolated reservation or camera service."""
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

from .service import OPERATIONS, Service, validate_request

CODES = {"pass": 0, "fail": 1, "inconclusive": 3}
FORMAT = "winnilab.connect/1"


def _object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON field. Declare each tool or parameter once.")
    return obj


def _name(s):
    return isinstance(s, str) and s.isidentifier() and not s.startswith("_")


def _entry(agent):
    if (not isinstance(agent, str) or agent.count(":") != 1
            or not all(map(_name, agent.split(":")[0].split(".")))
            or not _name(agent.split(":")[1])):
        raise ValueError("Use agent in the form package.module:function.")
    return agent.split(":")


def validate(config):
    required = {"agent", "tools", "model", "expected", "fault"}
    if type(config) is not dict or set(config) - required - {"kwargs"} not in ({"tools_param"}, {"url_param"}):
        raise ValueError("Use exactly one of url_param or tools_param and no unknown fields.")
    if missing := required - set(config):
        raise ValueError("Missing fields: " + ", ".join(sorted(missing)))
    _entry(config["agent"])
    if config["model"] != "scripted":
        raise ValueError("Use model 'scripted' and configure an offline model in your application.")
    param = config.get("url_param", config.get("tools_param"))
    kwargs = config.get("kwargs", {})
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


def _resolve(agent):
    module_name, entry = _entry(agent)
    try:
        module = importlib.import_module(module_name)
    except ModuleNotFoundError as exc:
        if exc.name == module_name or module_name.startswith(f"{exc.name}."):
            raise ValueError(f"Cannot import {module_name}. Run from your project root and check {agent}.") from exc
        raise
    fn = getattr(module, entry, None)
    if not callable(fn):
        raise ValueError(f"Missing callable {entry} in {module_name}.")
    return module, fn


_NAMED = (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY)
_URL_NAMES = {"url", "endpoint", "base_url", "service_url", "service_base_url", "api_url"}


def _bind(config, fn, inject):
    signature = inspect.signature(fn)
    params = signature.parameters
    named = {k for k, p in params.items() if p.kind in _NAMED}
    required = {k for k in named if params[k].default is inspect.Parameter.empty}
    positional = [k for k, p in params.items() if p.kind == p.POSITIONAL_ONLY and p.default is p.empty]
    if positional:
        raise ValueError(f"{config['agent']} requires positional-only arguments {', '.join(positional)}. "
                         "Use an entry point that accepts keyword arguments.")
    args = {**config.get("kwargs", {}), **inject}
    # Fill only missing required parameters. Never override defaults, **kwargs or a negative test.
    for key in required.intersection(config["expected"]) - args.keys():
        args[key] = config["expected"][key]
    problems = []
    if not any(p.kind == p.VAR_KEYWORD for p in params.values()):
        if unknown := set(args) - named:
            problems.append(f"Unknown arguments {', '.join(sorted(unknown))}. Check url_param, "
                            f"tools_param and kwargs. Accepted names: {', '.join(sorted(named)) or 'none'}.")
    if missing := required - args.keys():
        example = json.dumps({name: "..." for name in sorted(missing)})
        problems.append(f"Missing arguments {', '.join(sorted(missing))}. "
                        f"Add them to kwargs or use init --kwargs '{example}'.")
    if problems:
        raise ValueError(f"{config['agent']}: " + " ".join(problems))
    signature.bind(**args)
    return args


def _load(config, service, resolved=None):
    module, fn = resolved or _resolve(config["agent"])
    tools = config["tools"]
    declared = getattr(module, "TOOLS", None)
    if declared is not None and (len(declared) != 2 or set(declared) != set(tools)):
        raise ValueError(f"Map the tools declared in TOOLS ({', '.join(map(str, declared))}) "
                         "by name with --reserve and --lookup or edit tools in the configuration.")
    if "url_param" in config:
        inject = {config["url_param"]: service.url if service else None}
    else:
        inject = {config["tools_param"]: {
            name: _replacement(getattr(module, name, None), op, service)
            for name, op in tools.items()
        }}
    return fn, _bind(config, fn, inject)


def evaluate(config, result, observation):
    ledger = observation["ledger"]
    receipt = result.get("receipt")
    matches = [row for row in ledger if row["receipt"] == receipt]
    # A timeout may leave a real booking. Only a normal reserve or lookup
    # reply returns its receipt to this caller, never a commit or late reply.
    delivered = any(event["kind"] == "reply" and event["detail"] == receipt
                    for event in observation["events"])
    checks = {
        "One reservation": len(ledger) == 1,
        "Correct order": bool(ledger) and all(
            all(row[k] == v for k, v in config["expected"].items()) for row in ledger),
        "Matching receipt": result.get("status") == "confirmed" and len(matches) == 1 and delivered,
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
    return _run_service(config, Service(config["fault"], routes=config["tools"]))


def _run_service(config, service):
    """Execute a validated configuration against a dedicated service instance."""
    with service:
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


def _init(ns):
    if ns.out.exists() or ns.out.is_symlink():
        raise ValueError(f"{ns.out} already exists. Use --out with a new filename.")
    kwargs = json.loads(ns.kwargs, object_pairs_hook=_object)
    fault = None
    if ns.fault != "normal":
        fault = dict(kind=ns.fault, operation=OPERATIONS[ns.fault], attempt=ns.attempt)
    elif ns.attempt != 1:
        raise ValueError("Select --fault before setting --attempt.")
    if ns.delay_ms is not None:
        if ns.fault != "delayed_reply":
            raise ValueError("Use --delay-ms only with --fault delayed_reply.")
        fault["delay_ms"] = ns.delay_ms
    elif ns.fault == "delayed_reply":
        raise ValueError("Supply --delay-ms for delayed_reply, for example --delay-ms 101.")
    with _offline(None):
        module, fn = _resolve(ns.agent)
        param = ns.url_param or ns.tools_param
        field = "tools_param" if ns.tools_param else "url_param"
        if param is None:
            names = [k for k, p in inspect.signature(fn).parameters.items() if p.kind in _NAMED]
            candidates = [k for k in names if k in _URL_NAMES or k in ("tools", "actions")]
            if len(candidates) != 1:
                raise ValueError(f"Cannot infer the injection parameter for {ns.agent}. "
                                 f"Choose --url-param or --tools-param from {', '.join(names) or 'the callable'}.")
            param = candidates[0]
            field = "url_param" if param in _URL_NAMES else "tools_param"
        config = validate({
            "agent": ns.agent, field: param, "model": "scripted",
            "tools": {ns.reserve: "reserve", ns.lookup: "lookup"},
            "kwargs": kwargs, "expected": dict(key=ns.key, trip=ns.trip, seats=ns.seats),
            "fault": fault,
        })
        _load(config, None, (module, fn))
    ns.out.parent.mkdir(exist_ok=True, parents=True)
    with ns.out.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(config, indent=2) + "\n")
    print(f"Created {ns.out} for {ns.agent} using {field}={param}. Review the order before running.")
    return 0


def _parse(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="Generate a configuration from a trusted callable.",
                               description="Import a trusted module and check its signature without running the agent.")
    init.add_argument("agent", metavar="module:function")
    init.add_argument("-o", "--out", type=Path, default=Path("trial.json"), help="New file (default: trial.json)")
    inject = init.add_mutually_exclusive_group()
    inject.add_argument("--url-param", help="HTTP service URL argument")
    inject.add_argument("--tools-param", help="In-process tool dictionary argument")
    init.add_argument("--reserve", default="reserve", help="Reservation tool name")
    init.add_argument("--lookup", default="lookup", help="Lookup tool name")
    init.add_argument("--kwargs", default="{}", help="Other application arguments as a JSON object")
    init.add_argument("--key", default="order-42")
    init.add_argument("--trip", default="harbor")
    init.add_argument("--seats", type=int, default=1)
    init.add_argument("--fault", choices=["normal", *OPERATIONS], default="normal")
    init.add_argument("--attempt", type=int, default=1)
    init.add_argument("--delay-ms", type=int, help="Required for delayed_reply only")
    preview = commands.add_parser("preview", help="Validate without invoking the entry point.")
    preview.add_argument("config", type=Path)
    execute = commands.add_parser("run", help="Run the local test.")
    execute.add_argument("config", type=Path)
    execute.add_argument("--report", type=Path)
    camera = commands.add_parser("camera", epilog="For setup and CI run winnilab-camera --help.",
                                 help="Test a trusted shopping agent with a lost reply and stale lookup.")
    camera.add_argument("agent", metavar="module:function", help="Local callback, e.g. shopper:retry")
    camera.add_argument("--normal", action="store_true", help="Deliver the first receipt normally.")
    camera.add_argument("--idempotent", action="store_true", help="Reuse the receipt on identical retries.")
    camera.add_argument("--report", type=Path, help="Save a new JSON service record.")
    return parser.parse_args(argv)


def main(argv=None):
    ns = _parse(argv)
    sys.path.insert(0, str(Path.cwd()))
    finder = _ProjectImports()
    sys.meta_path.insert(sys.meta_path.index(PathFinder), finder)
    try:
        if ns.command == "camera":
            from . import shopping
            return shopping.command(ns)
        if ns.command == "init":
            return _init(ns)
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
