"""Run a trusted example, verify an exported trace or open the local lab."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys

from winnilab import bundle
from winnilab.cli import _publish
from .services import SERVICES


def digest(data):
    return sha256(bundle.canonical(data)).hexdigest()


def verify(path, execute):
    # A trace selects only three bounded values, never a module, path or callback.
    with path.open("rb") as stream:
        raw = stream.read(256 * 1024 + 1)
    if len(raw) > 256 * 1024:
        raise ValueError("Expected a lab trace of at most 256 KiB")
    trace = bundle.decode(raw)
    if not isinstance(trace, dict):
        raise ValueError("Expected a lab trace object")
    expected = trace.pop("digest", None)
    if digest(trace) != expected:
        raise ValueError("Trace checksum mismatch")
    result = execute(**{field: trace.get(field) for field in ("service", "policy", "fault")})
    if result["digest"] != expected:
        raise ValueError("Trace differs from the built-in agent. Verify custom agents in Python or check versions.")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(prog="winnilab-lab")
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="serve the live lab on loopback")
    demo.add_argument("--port", type=int, default=0)
    run = commands.add_parser("run", help="execute one offline experiment")
    run.add_argument("--service", choices=sorted(SERVICES), default="ferry")
    run.add_argument("--policy", choices=["local", "shared"], default="local")
    run.add_argument("--fault", choices=["none", "before", "after"], default="after")
    run.add_argument("-o", "--output", type=Path)
    check = commands.add_parser("verify", help="compare an exported trace with a fresh run")
    check.add_argument("path", type=Path)
    args = parser.parse_args(argv)
    try:
        from .adapter import execute
        if args.command == "demo":
            if not 0 <= args.port <= 65535:
                parser.error("Choose a valid loopback port")
            from .server import serve
            serve(execute, args.port)
            return 0
        if args.command == "run":
            result = execute(service=args.service, policy=args.policy, fault=args.fault)
            if args.output:
                _publish(args.output, bundle.canonical(result))
        else:
            result = verify(args.path, execute)
            print("Verified against a new execution.")
        print(f"{result['service']} / {result['policy']} / {result['fault']} · {result['status']}")
        print(result["reason"])
        print(f"Attempts {result['attempts']} · arrivals {result['calls']} · "
              f"held {len(result['ledger'])} · receipt {result['receipt'] or 'none'}")
        print("SHA-256", result["digest"])
        return int(args.command == "run" and result["status"] == "fail")
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Lab stopped. {exc}", file=sys.stderr)
        return 2
