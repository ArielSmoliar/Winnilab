"""Validate, freeze and reproduce a local private shadow review."""
import sys
from pathlib import Path

from winnilab.bundle import canonical

from ... import calibration as cal, pilot
from . import evaluate, freeze


def offline(event, args):
    if event.startswith(("socket.", "subprocess.", "os.exec", "os.spawn", "os.posix_spawn",
                         "os.system")):
        raise PermissionError("Offline study")


def read(folder, name):
    path = folder / (name + ".json")
    cal.require(not path.is_symlink() and path.is_file())
    return cal.read(path)


def run(action, folder, token=None, output=None):
    cal.require(folder.is_dir() and not folder.is_symlink())
    inputs = [read(folder, name) for name in ("plan", "training", "assignments")]
    digest, _ = freeze(*inputs)
    if action == "freeze":
        return digest
    if action == "validate":
        return "Plan, training and assignments valid. Holdout evidence unopened."
    cal.require(digest == token)
    # Open the held-out evidence only after checking the frozen commitment.
    outcomes, reviews = read(folder, "outcomes"), read(folder, "reviews")
    report, summary = evaluate(*inputs, digest, outcomes, reviews)
    files = {"report.json": report, "summary.json": canonical(summary) + b"\n"}
    if action == "evaluate":
        output.mkdir(mode=0o700)
        for name, content in files.items():
            with (output / name).open("xb") as stream:
                stream.write(content)
    else:
        cal.require(action == "verify" and not output.is_symlink())
        cal.require({p.name for p in output.iterdir()} == set(files))
        for name, content in files.items():
            path = output / name
            cal.require(not path.is_symlink() and path.is_file())
            with path.open("rb") as stream:
                cal.require(stream.read(len(content) + 1) == content)
    return pilot.digest([report.decode(), summary])


def main(argv):
    try:
        if len(argv) == 2 and argv[0] in ("validate", "freeze"):
            result = run(argv[0], Path(argv[1]))
        elif len(argv) == 4 and argv[0] in ("evaluate", "verify"):
            result = run(argv[0], Path(argv[1]), argv[2], Path(argv[3]))
        else:
            print("Usage: validate|freeze INPUT or evaluate|verify INPUT DIGEST OUTPUT",
                  file=sys.stderr)
            return 2
        print(result)
        return 0
    except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError):
        print("Rejected. Check authorization, split, frozen inputs and evidence. "
              "Evaluation needs a new directory.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.addaudithook(offline)
    raise SystemExit(main(sys.argv[1:]))
