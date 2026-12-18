"""Simulate a synthetic personal world, branch a saved month or run a population."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from . import world
from .runner import read


def sweep(seeds=10, days=30):
    """Each profile sees each seed once under every policy."""
    if type(seeds) is not int or not 1 <= seeds <= 100:
        raise ValueError("Choose 1–100 seeds")
    rows = []
    totals = {policy: Counter() for policy in world.POLICIES}
    for name in world.PERSONAS:
        for seed in range(seeds):
            results = {}
            for policy in totals:
                result = world.run(name, days, seed, policy)
                totals[policy].update(result["metrics"])
                results[policy] = dict(metrics=result["metrics"], digest=result["digest"])
            rows.append(dict(persona=name, seed=seed, results=results))
    return dict(days=days, worlds=len(rows), executions=len(rows)*len(totals),
                totals=totals, rows=rows)


def config_for(args):
    config = read(args.config) if args.config else {}
    keys = {"persona", "seed", "days", "profile", "lost_alert"}
    if args.command == "run" and not args.sdk:
        keys.add("policy")
    if type(config) is not dict or config.keys() - keys:
        raise ValueError("Allowed configuration fields are " + ", ".join(sorted(keys)))
    config.update({k: v for k, v in vars(args).items() if k in keys and v is not None})
    if "profile" in config and type(config["profile"]) is not dict:
        raise ValueError("Expected a profile object")
    return config


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("personas", help="List preset profiles")
    for name in ("run", "serve", "fork", "check", "sweep"):
        cmd = commands.add_parser(name)
        if name in ("run", "serve"):
            cmd.add_argument("--config", help="World JSON, overridden by individual options")
            cmd.add_argument("--persona", choices=tuple(world.PERSONAS))
            cmd.add_argument("--days", type=int)
            cmd.add_argument("--seed", type=int)
            cmd.add_argument("--lost-alert", action=argparse.BooleanOptionalAction, default=None)
        if name == "serve":
            cmd.add_argument("transport", choices=("http", "mcp"))
        if name == "run":
            group = cmd.add_mutually_exclusive_group()
            group.add_argument("--policy", choices=world.POLICIES)
            group.add_argument("--sdk", choices=("adk", "openai"),
                               help="Run an offline SDK decision tool instead of a built-in policy")
        if name in ("fork", "check"):
            cmd.add_argument("report", help="Saved built-in world or fork")
        if name == "fork":
            cmd.add_argument("--day", required=True, type=int, help="End-of-day checkpoint")
            cmd.add_argument("--policy", required=True, choices=world.POLICIES)
        if name == "sweep":
            cmd.add_argument("--seeds", type=int, default=10)
            cmd.add_argument("--days", type=int, default=30)
        if name in ("run", "fork", "sweep"):
            cmd.add_argument("--save", type=Path, help="Save full JSON to a new file and print a summary")
    args = parser.parse_args(argv)
    try:
        if args.command == "serve":
            from .living_tools import serve
            serve(args.transport, config_for(args))
            return 0
        if args.command == "personas":
            result = world.PERSONAS
        elif args.command == "sweep":
            result = sweep(args.seeds, args.days)
        elif args.command == "check":
            saved = world.replay(read(args.report))
            metrics = saved["metrics"]
            verdict = "fail" if metrics["violations"] else "pass"
            if not saved["state"]["tasks"]:
                verdict = "inconclusive"
            print(json.dumps(dict(verdict=verdict, digest=saved["digest"], metrics=metrics), indent=2))
            return {"fail": 1, "pass": 0, "inconclusive": 3}[verdict]
        elif args.command == "fork":
            result = world.fork(read(args.report), args.day, args.policy)
        else:
            config = config_for(args)
            if args.sdk:
                from .living_sdk import connect
                try:
                    config["decide"] = connect(args.sdk)
                except ImportError as exc:
                    raise ValueError(f"Install './labs/bring[{args.sdk}]' for this example") from exc
            result = world.run(**config)
        if getattr(args, "save", None):
            with args.save.open("x", encoding="utf-8") as stream:
                json.dump(result, stream, separators=(",", ":"), allow_nan=False)
                stream.write("\n")
            result = {k: result[k] for k in (
                "persona", "days", "seed", "policy", "changes", "metrics", "digest",
                "worlds", "executions", "totals") if k in result}
        print(json.dumps(result, indent=2, allow_nan=False))
        return 0
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Living Worlds error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
