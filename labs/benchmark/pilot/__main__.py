"""Plan, run, resume or verify a fictional Winnilab comparison."""
import argparse
import json
from pathlib import Path

from . import batch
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
    args = cli.parse_args()
    if args.live:
        if not args.max_calls or not args.max_cents or min(args.max_calls, args.max_cents) < 1:
            cli.error("live requires explicit positive call and spend limits")
        cli.error("live disabled: no approved price ceiling or provider adapter")
    if args.command != "plan" and not args.folder:
        cli.error("choose an existing planned folder")
    try:
        if args.command == "plan":
            plan = (batch.create(args.folder, args.seed, args.prompt) if args.folder
                    else batch.plan(args.seed, args.prompt))
            print(json.dumps(dict(planned=len(plan["assignments"]), cases=len(plan["cases"]),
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
