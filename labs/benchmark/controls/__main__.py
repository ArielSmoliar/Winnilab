"""Offline control matrix and private assignment replay."""
import argparse
from pathlib import Path

from winnilab.bundle import canonical, decode

from .suite import digest, prepare, run, verify


def write(path, value):
    with path.open("xb") as stream:
        stream.write(canonical(value))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("matrix")
    for name in ("prepare", "run", "verify"):
        command = commands.add_parser(name)
        command.add_argument("directory", type=Path)
        if name != "prepare":
            command.add_argument("commitment")
    args = parser.parse_args()
    if args.action == "matrix":
        plan = prepare("public-rehearsal")
        for row in run(plan, digest(plan))["records"]:
            observed = row["observed"]
            print(row["scenario_id"], row["policy"], observed["outcome"],
                  observed["effects"], observed["retry"])
        return
    folder = args.directory
    report = folder / "report.json"
    if args.action == "prepare":
        plan = prepare()
        folder.mkdir(mode=0o700)
        write(folder / "plan.json", plan)
        inputs = folder / "inputs"
        inputs.mkdir()
        for n, assignment in enumerate(plan["assignments"]):
            write(inputs / f"{n:03d}.json", assignment["participant"])
        print(digest(plan))
        return
    plan = decode((folder / "plan.json").read_bytes())
    for n, assignment in enumerate(plan["assignments"]):
        if (folder / f"inputs/{n:03d}.json").read_bytes() != canonical(assignment["participant"]):
            raise ValueError("tampered participant input")
    if args.action == "run":
        write(report, run(plan, args.commitment))
    else:
        verify(plan, args.commitment, decode(report.read_bytes()))
    print("All controls matched.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(f"Control check failed: {error}") from error
