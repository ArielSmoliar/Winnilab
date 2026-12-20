"""Validate a catalog or emit one record on stdout."""

import argparse
from pathlib import Path

from src.winnilab.bundle import MAX_BYTES, ContractError, canonical, decode

from .contract import HERE, compile_case, require, validate_suite


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path)
    parser.add_argument("--view", choices=("participant", "evaluator"))
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    if args.view and len(args.files) != 1:
        parser.error("choose one manifest file to export")
    files = args.files or sorted((HERE / "examples").glob("*.json"))
    try:
        cases = []
        for path in files:
            with path.open("rb") as source:
                cases.append(decode(source.read(MAX_BYTES + 1)))
        frozen = decode((HERE / "frozen.json").read_bytes())
        seen = validate_suite(cases, frozen)
        if not args.files:
            require(seen == frozen.keys(), "$.version", "restore missing revisions or pin new examples")
        if args.view:
            print(canonical(compile_case(cases[0], args.seed)[args.view]).decode())
        else:
            print("Validated", ", ".join(sorted(seen)))
    except (ContractError, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
