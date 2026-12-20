"""Reproduce a baseline locally. Do not interpolate user input into errors."""
import json
import sys

from . import HERE, check, freeze, read


def main(args):
    try:
        if not args:
            plan, training, validation = [read(HERE / name) for name in
                                          ("plan.json", "training.json", "holdout.json")]
            report = check(plan, training, validation, freeze(plan, training))
        elif len(args) == 3 and args[0] == "freeze":
            print(freeze(read(args[1]), read(args[2])))
            return 0
        elif len(args) == 5 and args[0] == "check":
            plan, training = read(args[1]), read(args[2])
            if freeze(plan, training) != args[3]:
                raise ValueError("Frozen plan or training history changed")
            report = check(plan, training, read(args[4]), args[3])
        else:
            raise ValueError("Use freeze PLAN TRAIN or check PLAN TRAIN COMMITMENT HOLDOUT")
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["all_calibrated"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
