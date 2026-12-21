"""Plan, run, resume or verify a fictional Winnilab comparison."""
import argparse
import json
from pathlib import Path

from . import batch, dispatch
from .matrix import estimate


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", nargs="?", choices=("plan", "run", "resume", "verify"), default="plan")
    cli.add_argument("folder", type=Path, nargs="?")
    cli.add_argument("--seed", default="361")
    cli.add_argument("--prompt", choices=("required", "spontaneous"), default="spontaneous")
    cli.add_argument("--live", action="store_true")
    cli.add_argument("--max-calls", type=int)
    cli.add_argument("--max-cents", type=int)
    cli.add_argument("--metered", action="store_true", help="exercise a turn-by-turn budget offline")
    cli.add_argument("--ceiling-cents", type=int, help="maximum spend per provider request")
    cli.add_argument("--commitment", help="the retained digest printed when sealing a metered plan")
    cli.add_argument("--export", type=Path, help="new directory for sanitized metered status")
    args = cli.parse_args()
    if args.live:
        if not args.max_calls or not args.max_cents or min(args.max_calls, args.max_cents) < 1:
            cli.error("live requires explicit positive call and spend limits")
        cli.error("no CLI provider is registered. Use the reviewed Python adapter interface.")
    if not args.metered and any(x is not None for x in (args.max_calls, args.max_cents,
                                                        args.ceiling_cents, args.commitment, args.export)):
        cli.error("use --metered to apply limits or export dispatch status")
    if args.command != "plan" and not args.folder:
        cli.error("choose an existing planned folder")
    try:
        if args.metered:
            if args.command == "plan":
                if args.commitment or args.export:
                    cli.error("a new plan produces its own commitment")
                spec = dispatch.prepare(args.seed, args.prompt, configs=["fixture-a", "fixture-b"],
                                        max_calls=args.max_calls, max_cents=args.max_cents,
                                        ceiling=args.ceiling_cents)
                preview = dispatch.preview(spec)
                if args.folder:
                    preview["commitment"] = dispatch.create(args.folder, spec)
                print(json.dumps(preview, indent=2))
                return 0
            if not args.commitment or any(v is not None for v in (args.max_calls, args.max_cents,
                                                                    args.ceiling_cents)):
                cli.error("supply only the original --commitment. Limits are sealed at plan time.")
            if args.command != "verify":
                dispatch.run(args.folder, args.commitment, resume=args.command == "resume")
            result = dispatch.verify(args.folder, args.commitment, args.export)
            print(json.dumps(result, indent=2))
            return int(result["complete"] != result["planned"])
        if args.command == "plan":
            plan = (batch.create(args.folder, args.seed, args.prompt) if args.folder
                    else batch.plan(args.seed, args.prompt))
            print(json.dumps(dict(planned=len(plan["assignments"]), cases=len(plan["cases"]),
                                  cells=len(plan["cases"]), configurations=4,
                                  prompt=args.prompt, concurrency=plan["concurrency"],
                                  deadline_ms=plan["deadline_ms"], cost_cents=plan["cost_range_cents"],
                                  expansion_estimate=estimate()), indent=2))
            return 0
        result = (batch.verify(args.folder) if args.command == "verify"
                  else batch.run(args.folder, resume=args.command == "resume"))
        print(json.dumps(result, indent=2))
        return int(result["complete"] != result["planned"])
    except (ValueError, OSError, KeyError, TypeError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
