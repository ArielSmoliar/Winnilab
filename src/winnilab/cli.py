"""Command-line interface for offline runs, verification and inspection."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

from . import booking, bundle, recording
from .comparison import compare


def _publish(path, data):
    # Link only a completely written file. link() atomically fails if the name exists.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        try:
            temp.write(data)
            temp.close()
            os.link(temp.name, path)
        except FileExistsError as exc:
            raise bundle.ContractError(f"{path} already exists. Choose a new output path.") from exc
        finally:
            os.unlink(temp.name)


def _difference(actual, expected, path):
    if type(actual) is not type(expected):
        return path
    if isinstance(actual, dict):
        for key, value in actual.items():
            field = f"{path}.{key}"
            if key not in expected:
                return field
            if changed := _difference(value, expected[key], field):
                return changed
        if extra := expected.keys() - actual.keys():
            return f"{path}.{min(extra)!r}"
    elif isinstance(actual, list):
        for i, (a, b) in enumerate(zip(actual, expected)):
            if changed := _difference(a, b, f"{path}[{i}]"):
                return changed
        if len(actual) != len(expected):
            return f"{path}[{min(len(actual), len(expected))}]"
    elif actual != expected:
        return path
    return None


def _behavior(event):
    return {key: value for key, value in event.items() if key != "provenance"}


def replay(path):
    saved = bundle.load_bundle(path, execute=True)
    fresh = booking.run(saved["scenario"], label=saved["label"],
                        recordings=saved["recordings"] if saved["version"] == 2 else None)
    changed = _difference(fresh["initial_state"], saved["initial_state"], "initial_state")
    if not changed:
        for i, (actual, expected) in enumerate(zip(fresh["events"], saved["events"]), 1):
            changed = _difference(_behavior(actual), _behavior(expected), f"event {i}")
            if changed:
                break
        else:
            counts = len(fresh["events"]), len(saved["events"])
            if counts[0] != counts[1]:
                changed = f"event {min(counts) + 1} missing or extra"
            else:
                changed = _difference(fresh["checks"], saved["checks"], "checks")
    if changed:
        raise bundle.ContractError(f"Replay mismatch at {changed}. Verify scenario and component versions.")
    return saved


def main(argv=None):
    parser = argparse.ArgumentParser(prog="winnilab")
    commands = parser.add_subparsers(dest="command", required=True)
    simulate = commands.add_parser("interventions", help="simulate and verify independent jobs")
    simulate.add_argument("-o", "--output", required=True, type=Path)
    check = commands.add_parser("verify-interventions", help="check a report against a retained source")
    for command in (simulate, check):
        command.add_argument("source", type=Path)
        command.add_argument("--trusted-source", action="store_true", required=True,
                             help="assert the source is a complete, trusted simulation")
        command.add_argument("--backend", choices=("python", "native", "auto"), default="auto")
    check.add_argument("report", type=Path)
    audit = commands.add_parser("reconcile", help="check normalized service evidence")
    audit.add_argument("requirements", type=Path)
    audit.add_argument("evidence", type=Path)
    audit.add_argument("--trusted-source", action="store_true",
                       help="assert independently verified provenance and coverage declarations")
    sample = commands.add_parser("sample", help="export the packaged offline booking run")
    sample.add_argument("-o", "--output", required=True, type=Path)
    run = commands.add_parser("run", help="simulate a booking scenario")
    run.add_argument("scenario", type=Path)
    run.add_argument("-o", "--output", required=True, type=Path)
    run.add_argument("--label", default="Booking run")
    run.add_argument("--recordings", type=Path, help="use offline recordings and save a checkpoint")
    fork = commands.add_parser("fork", help="restore before the day 4 handoff")
    fork.add_argument("parent", type=Path)
    fork.add_argument("--policy", required=True, choices=("local", "shared"))
    fork.add_argument("-o", "--output", required=True, type=Path)
    diff = commands.add_parser("compare", help="align two histories by logical operation")
    diff.add_argument("parent", type=Path)
    diff.add_argument("child", type=Path)
    verify = commands.add_parser("replay", help="recompute and verify a saved run")
    verify.add_argument("path", type=Path)
    view = commands.add_parser("view", help="inspect a saved run locally")
    view.add_argument("path", type=Path)
    view.add_argument("--neutral", action="store_true")
    view.add_argument("--port", type=int, default=0)
    args = parser.parse_args(argv)
    try:
        if args.command in ("interventions", "verify-interventions"):
            from .interventions import intervention_backend, verified_interventions, verify_interventions

            backend = intervention_backend(args.backend)
            with args.source.open("rb") as f:
                source = f.read(bundle.MAX_BYTES + 1)
            if args.command == "interventions":
                report = verified_interventions(source, trusted=args.trusted_source, backend=backend)
                _publish(args.output, report)
                print(f"Verified and saved {args.output} ({backend} backend)")
            else:
                with args.report.open("rb") as f:
                    report = f.read(bundle.MAX_BYTES + 1)
                verify_interventions(source, report, trusted=args.trusted_source, backend=backend)
                print(f"Verified {args.report} ({backend} backend)")
            return 0
        if args.command == "reconcile":
            from .reconcile import reconcile

            report = reconcile(bundle._read(args.requirements), bundle._read(args.evidence),
                               trusted=args.trusted_source)
            print(json.dumps(report, indent=2))
            return {"pass": 0, "fail": 1, "inconclusive": 3}[report["verdict"]]
        if args.command == "sample":
            from .sample import example
            parent = example()
            _publish(args.output, bundle.canonical(parent))
            print(f"Saved {args.output}. Inspect with winnilab view or verify with winnilab replay.")
            return 0
        if args.command == "view":
            if not 0 <= args.port <= 65535:
                parser.error("port must be between 0 and 65535")
            from .viewer import serve
            serve(bundle.load_bundle(args.path), neutral=args.neutral, port=args.port)
            return 0
        if args.command == "compare":
            report = compare(bundle.load_bundle(args.parent), bundle.load_bundle(args.child))
            print(json.dumps(report, indent=2))
            return 0
        if args.command == "fork":
            result = booking.fork(bundle.load_bundle(args.parent, execute=True), args.policy)
            _publish(args.output, bundle.canonical(result))
        elif args.command == "run":
            records = recording.load(args.recordings) if args.recordings else None
            result = booking.run(bundle.load_scenario(args.scenario), label=args.label,
                                 recordings=records)
            _publish(args.output, bundle.canonical(result))
        else:
            result = replay(args.path)
            print("match", end=": ")
        checks = result["checks"]
        print(f"{checks['status']}: {checks['reason']} ({len(result['events'])} events)")
        print(f"behavior_digest={result['behavior_digest']}")
        print(f"integrity_digest={result['integrity_digest']}")
        if args.command == "replay":
            return 0
        return {"pass": 0, "fail": 1, "inconclusive": 2}[checks["status"]]
    except (bundle.ContractError, OSError) as exc:
        print(f"winnilab: {exc}", file=sys.stderr)
        return 2
