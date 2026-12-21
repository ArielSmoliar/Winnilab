"""Rehearse or independently reproduce the scripted blind matrix in a local directory."""
from argparse import ArgumentParser
from pathlib import Path

from labs.benchmark.pilot.batch import packed, save
from labs.benchmark.scenarios.contract import digest

from .rehearsal import plan, rehearse
from .report import report


def artifacts():
    manifest, cases = plan()
    if digest(manifest) != Path(__file__).with_name("manifest-v1.sha256").read_text().strip():
        raise ValueError("schedule drift, review a successor revision before executing")
    yield "manifest.json", packed(manifest)
    rows, records, diagnostics, linked, regression = rehearse(manifest, cases)
    outputs = report(manifest, rows, records, diagnostics, linked)
    yield "assignments.jsonl", b"".join(map(packed, rows))
    yield "diagnostics.jsonl", b"".join(map(packed, diagnostics))
    yield "records.json", packed(records)
    yield "camera.json", packed(regression)
    for name, output in outputs.items():
        yield name, packed(output)


def process(path, *, verify):
    if not verify:
        path.mkdir(mode=0o700)
    for name, payload in artifacts():
        file = path / name
        if verify:
            if file.stat().st_size != len(payload) or file.read_bytes() != payload:
                raise ValueError(f"reproduction failed for {name}")
        else:
            save(file, payload)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("run", "verify"))
    cli.add_argument("folder", type=Path)
    args = cli.parse_args()
    try:
        process(args.folder, verify=args.action == "verify")
    except (OSError, ValueError) as error:
        cli.error(str(error))
    print("Scripted only. 3,000 primary assignments, 2 separate diagnostics, 0 model calls. See report.json.")


if __name__ == "__main__":
    main()
