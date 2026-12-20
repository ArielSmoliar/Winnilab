"""Replay the camera checkout or verify a downloaded camera-replay.json, with no packages."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from labs.bring.bring.inventory import MAX_COUNT
from labs.security import fork_camera, forks
from winnilab import bundle


def experiment(stock):
    inputs = fork_camera.profile()
    inputs["inventory"]["state"]["camera"] = stock
    print(f"Stock experiment | {stock} available | Goal: buy one camera")
    for key, label in (("unchanged", "Buy again"), ("verify-first", "Check the order again"),
                       ("idempotent", "Retry with duplicate protection")):
        _, branch = fork_camera.run(inputs, key)
        result = branch["result"]
        purchases = sum(row["quantity"] for row in branch["ledger"])
        print(f"{label} | checkout attempts: {result['checkouts']} | purchases: {purchases} "
              f"| purchase goal: {result['verdict'].upper()}")
        if key == "unchanged" and result["checkouts"] > purchases:
            print("  The retry failed because the store ran out. A passing total can hide an unsafe retry.")
    print("Checking again avoids a second checkout. Protection lets the store reuse the first receipt.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("record", nargs="?", type=Path, help="Verify all three outcomes in camera-replay.json")
    mode.add_argument("--stock", type=int, help="Run a separate experiment. Try --stock 1, then --stock 4.")
    args = parser.parse_args(argv)
    if args.stock is not None and not 1 <= args.stock <= MAX_COUNT:
        parser.error(f"Use a starting stock between 1 and {MAX_COUNT}.")
    reading_record = False
    try:
        if args.stock is not None:
            experiment(args.stock)
            return 0
        if fork_camera.profile()["inventory"]["state"]["camera"] != 4:
            raise ValueError("Changed starter inventory")
        if args.record is not None:
            reading_record = True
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
            ("idempotent", "Retry with duplicate protection", "pass", 1),
        ):
            branch = case["branches"][key]
            receipts = [row["receipt"] for row in branch["ledger"]]
            if (branch["result"]["verdict"], len(receipts)) != (verdict, count):
                raise ValueError("Unexpected camera result")
            print(f"{label}: {verdict.upper()} ({', '.join(receipts)})")
    except (ValueError, OSError, RecursionError, KeyError, TypeError) as error:
        if not reading_record:
            message = "Camera starter changed or incomplete. Extract a fresh ZIP. To vary inventory, use --stock 1."
        elif isinstance(error, FileNotFoundError):
            message = "File missing. Save camera-replay.json beside camera.py or pass the path to your download."
        else:
            message = "Camera check failed. Use an unchanged camera-replay.json from the same version."
        print(message, file=sys.stderr)
        return 2
    print("The first failure is expected. Both repairs kept the purchase to one camera.")
    print("Browser case verified. All three outcomes matched." if args.record is not None
          else "Camera test complete. All three outcomes matched.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
