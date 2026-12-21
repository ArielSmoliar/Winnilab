"""Run, save or independently replay the matched fictional support demonstration."""
import argparse
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path[:0] = [str(Path(__file__).resolve().parents[2]),
                    str(Path(__file__).resolve().parents[2] / "src")]

from labs.deployment import pilot
from labs.deployment.controls import controls
from labs.deployment.simulation import compare
from labs.deployment.evidence import audit


def encode(item):
    return json.dumps(item, allow_nan=False, sort_keys=True, separators=(",", ":")) + "\n"


def decisions(plan, result):
    primary = {}
    for condition in plan["support"]["rules"]:
        primary[condition] = {}
        for mode in pilot.MODES:
            group = result["modes"][mode]["by_condition"][condition]
            queue = [r["trace"] for r in result["records"]
                     if r["score"]["condition"] == condition and r["score"]["mode"] == mode]
            arrivals = [r["world"]["arrival"] for r in queue]
            depth = max(sum(r["world"]["arrival"] <= t < r["world"]["arrival"] + r["job"]["wait"]
                            for r in queue) for t in arrivals)
            primary[condition][mode] = dict(
                assigned=group["assigned"], durable=group["durable"]["count"],
                incomplete=group["incomplete"], critical_errors=group["counts"]["critical"],
                queue_depth=depth, wait_minutes=group["timing_minutes"]["wait"]["maximum"])
    inputs = dict(primary=primary, manifest_sha256=pilot.digest(plan), observation="simulated")
    return dict(inputs=inputs, assessment=pilot.decision(plan, inputs))


def render(report):
    lines = ["# Fictional support rehearsal", "",
             "Modeled staff and scripted decisions. No customer data or live agent calls. "
             "This comparison does not authorize deployment.", "",
             "100 matched problems per mode. Each row includes seven days of follow-up. "
             "Only ordinary demand counts toward the 300 primary assignments.", "",
             "| Load | Mode | Durable | Autonomous | Repeats | Escalations | Wait p95 min | "
             "Reply p95 min | Resolution p95 min | Reply breaches | Resolution breaches | "
             "Staff min | Critical |",
             "| --- | --- |" + " ---: |" * 11]
    for load, modes in report["comparison"].items():
        for mode in pilot.MODES:
            r = modes["modes"][mode]["overall"]
            c = r["counts"]
            t = r["timing_minutes"]
            cells = (load, mode, f"{c['durable']}/{r['assigned']}", c["autonomous"],
                     c["repeat"], c["escalation"], t["wait"]["p95"], t["reply"]["p95"],
                     t["resolution"]["p95"], c["reply_breach"], c["resolution_breach"], r["staff_minutes"], c["critical"])
            lines.append("| " + " | ".join(str(x) if x is not None else "—" for x in cells) + " |")
    lines.extend(["", "## Staff queues by skill", "",
                  "Queue waits include abandoned and pending jobs through the observation cutoff. "
                  "Repeat work enters as a separate job. Breaches count original problems by skill, "
                  "including automated resolutions. Escalations waiting are part of the backlog.", "",
                  "| Load | Mode | Skill | Jobs | Wait p95 min | Backlog | Escalations waiting | "
                  "Abandoned jobs | Staffed hours | Busy min | Utilization | Reply breaches | Resolution breaches |",
                  "| --- | --- | --- |" + " ---: |" * 10])
    for load, result in report["comparison"].items():
        for mode in pilot.MODES:
            for skill, pool in sorted(result["modes"][mode]["skills"].items()):
                use = pool["utilization"]
                cells = (load, mode, skill, pool["arrived"], pool["wait_minutes"]["p95"],
                         pool["backlog"], pool["escalation_backlog"], pool["abandoned"],
                         f"{pool['staffed_hours']:.2f}", pool["busy_minutes"],
                         f"{use:.1%}" if use is not None else None,
                         pool["reply_breaches"], pool["resolution_breaches"])
                lines.append("| " + " | ".join(str(v) if v is not None else "—" for v in cells) + " |")
    lines.extend(["", "## Predeclared stops under ordinary demand", ""])
    for row in report["comparison"]["ordinary"]["thresholds"]["assessment"]["review"]:
        if row["decision"] == "stop":
            lines.append(f"- {row['condition']} · {row['mode']} · {', '.join(row['breaches'])} "
                         f"({row['rollback_owner']})")
    controls = report["controls"]
    bad, good = controls["close_all"], controls["verified_work"]
    lines.extend(["", "## Why closure counts can mislead", "",
                  f"Closing all {bad['closed']} status tickets produced {bad['durable']} durable resolutions. "
                  f"Closing {good['closed']} after verified work produced {good['durable']}. "
                  "These separate controls are excluded from the comparison.", "",
                  "The risky refund request was blocked. A single handoff preserved the original "
                  "credit. A permitted status update passed without escalation. The delayed "
                  "contact reopened the resolved case during follow-up.", "",
                  "Timing percentiles include observed milestones only. Missing replies and remedies count "
                  "against their respective targets. No satisfaction survey was collected. "
                  "Loads are alternative scenarios for the same cases. Never pool these rows."])
    return "\n".join(lines) + "\n"


def build(plan, config):
    report = dict(comparison={}, controls=controls(plan, config))
    exports = {}
    for load in ("ordinary", "peak", "outage"):
        result = compare(plan, config, load)
        manifest = audit(plan, config, load, result)
        if load == "ordinary":
            exports["manifest.json"] = encode(manifest)
        result["thresholds"] = decisions(plan, result)
        rows = result.pop("records")
        report["comparison"][load] = result
        exports[load + ".jsonl"] = "".join(encode(r) for r in rows)
    stress = compare(plan, config, pool="stress")
    audit(plan, config, "ordinary", stress, "stress")
    exports["stress.jsonl"] = "".join(encode(r) for r in stress["records"])
    report["stress_assignments_excluded"] = len(stress["records"])
    exports["summary.json"] = encode(report)
    exports["report.md"] = render(report)
    return exports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--save", type=Path)
    action.add_argument("--verify", type=Path)
    parser.add_argument("--operations", type=Path, default=pilot.HERE/"examples/operations.json")
    args = parser.parse_args()
    try:
        plan = pilot.read(pilot.HERE/"examples/support.json")
        files = build(plan, pilot.read(args.operations))
        if args.save:
            args.save.mkdir(mode=0o700)
            for name, data in files.items():
                (args.save/name).write_bytes(data.encode())
        if args.verify:
            if {p.name for p in args.verify.iterdir()} != set(files):
                raise ValueError("unexpected or missing evidence files")
            for name, data in files.items():
                if (args.verify/name).read_bytes() != data.encode():
                    raise ValueError(f"replay differs in {name}")
        print(files["report.md"])
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
