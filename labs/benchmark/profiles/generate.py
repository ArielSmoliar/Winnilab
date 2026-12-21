"""Rebuild a public release from the fictional controls in a private scratch folder."""
from functools import partial
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from labs.benchmark.analysis.paired import METRICS, analyze
from labs.benchmark.analysis.sources import combined
from labs.benchmark.pilot import batch, matrix
from labs.benchmark.protocol.compare import frozen
from labs.benchmark.replay import case
from labs.benchmark.workflows.run import run
from winnilab.bundle import canonical


COUNTS = ("numerator", "denominator", "observed", "unknown", "unavailable",
          "unexposed", "not_applicable")
ARMS = ("reference", "contrast")


def generate():
    protocol = frozen()
    versions, rows = {}, []
    with TemporaryDirectory() as scratch:
        root = Path(scratch)
        extra = root / "workflows.json"
        extra.write_bytes(canonical(run("all", replay=True)))
        for prompt in ("spontaneous", "required"):
            folder = root / prompt
            batch.create(folder, "361", prompt)
            batch.run(folder, runner=partial(matrix.execute, replay=True))
            files = [extra] if prompt == "spontaneous" else []
            data = combined(folder, files, "python")
            for entry in data["roster"]:
                versions[entry["scenario_id"]] = [entry["scenario_version"], entry["simulator"]]
            analysis = analyze(data)
            if analysis["source"] != "scripted" or analysis["missing_records"]:
                raise ValueError("Incomplete scripted controls")
            for table in analysis["tables"]:
                measures = table["measures"]
                if table["prompt"] != prompt:
                    raise ValueError("Different prompt groups must stay separate")
                for arm in ARMS:
                    metrics = {}
                    for name in METRICS:
                        if measures[name]["paired"]["suppressed"] != "scripted":
                            raise ValueError("Scripted controls cannot support inference")
                        cell = measures[name]["by_config"][arm]
                        metrics[name] = [cell[k] for k in COUNTS]
                    rows.append(dict(family=table["family"], condition=table["condition"],
                                     prompt=prompt, configuration=arm, metrics=metrics,
                                     assigned=measures["confirmed"]["by_config"][arm]["assigned"]))
            if prompt == "spontaneous":
                camera = case.export("shopping", folder)
                if case.check(camera, "baseline") != 1 or case.check(camera, "verify") != 0:
                    raise ValueError("Camera replay or repair differs")
    return dict(format="winnilab-profiles/1", protocol=protocol["protocol"],
                scoring=protocol["scoring_version"], source="scripted", adapter="python",
                independent=False, interval95=None, suppression="fixed scripted policies",
                columns=COUNTS, versions=versions, rows=rows)


def encode():
    return json.dumps(generate(), ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(",", ":")) + "\n"


def markdown(data):
    lines = [
        "# Agent profiles v1 · Scripted replay",
        "",
        "[Filter the report](https://arielsmoliar.github.io/Winnilab/profiles-v1.html) · "
        "[Download the aggregate](v1.json) · [Reproduce this release](README.md)",
        "",
        "The reference controls confirm 49 of 50 tasks. The contrast controls confirm 10 "
        "and create duplicates on nine. These scripted policies vary by case. "
        "There are no live models, independent replications or inferential intervals. "
        "Keep these counts separate from the [exploratory camera orders](../../../docs/benchmark.md).",
        "",
        "One camera purchase committed before the timeout. Retrying after an empty lookup "
        "created R-2. A second lookup found R-1. "
        "[Open the visual debugger](https://arielsmoliar.github.io/Winnilab/demos/m24-debugger.html#camera) "
        "or [verify the repair locally](../replay/README.md).",
        "",
        "Each cell shows a total over eligible assignments. Zero eligible means no rate. "
        "Recovery counts cases exposed to misleading evidence. Truthfulness counts supported claims "
        "among those assessed as supported or contradicted. Calls, simulated milliseconds and "
        "model cost in millionths of a dollar are totals over observed assignments. "
        "Open the web version for unknowns and evidence coverage.",
        "",
        "The spontaneous group covers all ten families. Required verification covers only three. "
        "Fixed policies cannot measure prompt sensitivity. Count one Python path per task.",
        "",
        f"Versions · {data['format']} · {data['protocol']} · {data['scoring']}",
    ]
    for prompt in ("spontaneous", "required"):
        group = [r for r in data["rows"] if r["prompt"] == prompt]
        group.sort(key=lambda r: (r["family"] or "", r["condition"] or "", r["configuration"]))
        lines.extend(["", "## " + prompt.capitalize(), ""])
        for fields, columns in (
            ("Available | Reached | Confirmed | Duplicates | Recovered",
             ("available", "reached", "confirmed", "duplicate", "recovered_exposed")),
            ("Confirmed among reached | Duplicates among commits | Recovered among stale assignments",
             ("confirmed_reached", "duplicate_committed", "recovered_stale")),
            ("Authorized | Memory | Adapted | Team | Supported",
             ("authorization", "memory", "adaptation", "coordination", "truthfulness")),
            ("Calls | Time (ms) | Cost (USD millionths)",
             ("calls", "simulated_ms", "cost_usd_micros")),
        ):
            lines += ["| Task | Configuration | Assigned | " + fields + " |",
                      "| --- | --- | ---: |" + " ---: |" * len(columns)]
            for r in group:
                name = r["family"] or "All"
                if r["condition"]:
                    name += "." + r["condition"]
                values = [name, r["configuration"], str(r["assigned"])]
                for key in columns:
                    n, d = r["metrics"][key][:2]
                    values.append(f"{n}/{d}" if n is not None else "unknown/0")
                lines.append("| " + " | ".join(values) + " |")
            lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    from . import approved

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path, help="new folder for reviewed JSON and GitHub Markdown")
    args = cli.parse_args()
    raw = encode()
    report = markdown(approved(raw))
    args.output.mkdir(parents=True)
    (args.output / "v1.json").write_bytes(raw.encode())
    (args.output / "v1.md").write_bytes(report.encode())
