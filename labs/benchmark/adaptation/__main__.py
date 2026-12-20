"""Compare adaptation on matched fictional updates and unchanged controls."""
import argparse
import json
from pathlib import Path

from .run import suite


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--save", type=Path)
    group.add_argument("--verify", type=Path)
    args = parser.parse_args()
    result = suite()
    data = json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"
    try:
        if args.save:
            with args.save.open("xb") as stream:
                stream.write(data)
        if args.verify and args.verify.read_bytes() != data:
            parser.error("saved evidence differs from the replay")
    except (ValueError, OSError):
        parser.error("cannot save or read the evidence")
    print(json.dumps(result["by_policy"], indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
