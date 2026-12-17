"""Rebuild a portable Regression Studio comparison before using it in CI."""
import argparse
import asyncio
import json
from pathlib import Path

from .cli import unique
from .suite import STRATEGIES, TARGETS, run_suite

FORMAT = "winnilab.regression/1"
MAX_BYTES = 1024 * 1024


async def build(target, strategy):
    """Execute both sides from scratch. A report can select only built-in code."""
    if type(target) is not str or target not in TARGETS:
        raise ValueError("target: unknown suite")
    if type(strategy) is not str or strategy not in STRATEGIES:
        raise ValueError("strategy: unknown policy")
    return dict(format=FORMAT, target=target, strategy=strategy,
                baseline=await run_suite(target, "baseline"),
                trial=await run_suite(target, strategy))


def _match(actual, expected, path):
    # JSON object order is insignificant. Array order and exact scalar types matter.
    if type(actual) is not type(expected):
        raise ValueError(f"{path}: expected {type(expected).__name__}")
    if isinstance(expected, dict):
        for key, value in expected.items():
            if key not in actual:
                raise ValueError(f"{path}.{key}: missing field")
            _match(actual[key], value, f"{path}.{key}")
        for key in actual:
            if key not in expected:
                raise ValueError(f"{path}[{ascii(key)[:80]}]: unexpected field")
    elif isinstance(expected, list):
        if len(actual) != len(expected):
            raise ValueError(f"{path}: expected {len(expected)} entries, found {len(actual)}")
        for i, (item, reference) in enumerate(zip(actual, expected)):
            _match(item, reference, f"{path}[{i}]")
    elif actual != expected:
        raise ValueError(f"{path}: does not match replay, expected {expected!r}")


async def verify(report):
    """Return fresh results only if every field matches the supplied evidence."""
    if type(report) is not dict:
        raise ValueError("report: expected an object")
    if report.get("format") != FORMAT:
        raise ValueError(f"format: expected {FORMAT}")
    fresh = await build(report.get("target"), report.get("strategy"))
    _match(report, fresh, "report")
    return fresh


def _read(path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Report exceeds 1 MiB")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique)


def _write(path, report):
    data = (json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()
    if len(data) > MAX_BYTES:
        raise ValueError("Report exceeds 1 MiB")
    with path.open("xb") as stream:
        stream.write(data)


def _summarize(rows, label):
    if not rows or any(not row["checks"] for row in rows):
        raise ValueError(f"{label}: incomplete suite")
    failed = 0
    for row in rows:
        misses = [key for key, ok in row["checks"].items() if ok is not True]
        if misses:
            failed += 1
            print(f"  {label} · {row['service']} · {row['fault']} · {', '.join(misses)}")
    print(f"{label}: {len(rows) - failed}/{len(rows)} passed")
    return failed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="run both policies and require a passing trial")
    run.add_argument("target", choices=TARGETS)
    run.add_argument("--strategy", choices=STRATEGIES, default="candidate")
    run.add_argument("-o", "--output", type=Path, help="save to a new JSON file")
    for name, help_text in (("verify", "reproduce every result, including failures"),
                            ("check", "verify and require a failing baseline and passing trial")):
        commands.add_parser(name, help=help_text).add_argument("file", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            report = asyncio.run(build(args.target, args.strategy))
            if args.output is not None:
                _write(args.output, report)
        else:
            report = asyncio.run(verify(_read(args.file)))
            print("Verified: exact replay")
        print(f"{report['target']} · {report['strategy']}")
        control = _summarize(report["baseline"], "Baseline")
        failures = _summarize(report["trial"], "Trial")
    except (ImportError, OSError, ValueError, RecursionError) as error:
        parser.error(str(error))
    if args.command == "verify":
        return 0
    if args.command == "check" and not control:
        print("FAIL · no baseline failure reproduced")
        return 1
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
