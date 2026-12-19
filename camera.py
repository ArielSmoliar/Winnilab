"""Replay the camera checkout or verify a downloaded camera.json, with no packages."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from labs.security import forks
from winnilab import bundle


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", nargs="?", type=Path, help="Browser download to verify")
    args = parser.parse_args(argv)
    try:
        if args.record is not None:
            with args.record.open("rb") as source:
                case = bundle.decode(source.read(bundle.MAX_BYTES + 1))
            if forks.verify(case) != "camera":
                raise ValueError("Wrong example")
        else:
            case = forks.regression("camera")
        print("Camera checkout | Goal: buy one camera")
        for key, label, verdict, count in (
            ("unchanged", "Buy again", "fail", 2),
            ("verify-first", "Check the order again", "pass", 1),
            ("idempotent", "Replay with duplicate protection", "pass", 1),
        ):
            branch = case["branches"][key]
            receipts = [row["receipt"] for row in branch["ledger"]]
            if (branch["result"]["verdict"], len(receipts)) != (verdict, count):
                raise ValueError("Unexpected camera result")
            print(f"{label}: {verdict.upper()} ({', '.join(receipts)})")
    except FileNotFoundError:
        print("File missing. Save camera.json beside camera.py or pass the path to your download.", file=sys.stderr)
        return 2
    except (ValueError, OSError, RecursionError):
        print("Camera check failed. Use an unchanged camera.json from the same version.", file=sys.stderr)
        return 2
    print("The first failure is expected. Both repairs kept the purchase to one camera.")
    print("Browser case verified. All three outcomes matched." if args.record is not None
          else "Camera test complete. All three outcomes matched.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
