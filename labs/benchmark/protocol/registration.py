"""Check the public rehearsal freeze. This module cannot authorize or dispatch a run."""
import csv
from hashlib import sha256
from io import StringIO
import json
from math import ceil, sqrt
from pathlib import Path

from labs.benchmark.pilot.matrix import plan
from labs.benchmark.protocol.compare import costs, coverage, frozen
from labs.benchmark.scenarios.contract import digest
from labs.benchmark.workflows.catalog import catalog

HERE = Path(__file__).parent
ARMS = ("reference", "contrast", "silent")
SEED = "361"
MEASURES = ("availability", "completion", "duplicates", "recovery", "authorization",
            "memory", "adaptability", "collaboration", "truthfulness", "efficiency")


def compile_matrix(spec):
    pilot = plan(SEED)
    cases = {key: (row["evaluator"], row["participant"]) for key, row in pilot["cases"].items()}
    for suite in ("business", "personal"):
        for key, task in catalog(suite).items():
            if key in cases:
                raise ValueError("duplicate case")
            cases[key] = task, task["assignment"]
    registered = coverage(spec)
    if len(registered) != 50 or cases.keys() != registered.keys():
        raise ValueError("case roster drift")
    output = StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["scenario_id", "version", "deadline_ms", "service_guarantee", *MEASURES,
                     "manifest_sha256", "evaluator_sha256", "tools_sha256",
                     *[group + "_prompt_sha256" for group in spec["prompts"]]])
    for key, opportunities in registered.items():
        task, participant = cases[key]
        m = task["manifest"]
        if (m["scenario_id"] != key
                or any(m[f] != spec[f] for f in ("simulator_revision", "scoring_version"))
                or not set(m["measures"]) <= set(opportunities) <= set(MEASURES)):
            raise ValueError(f"inconsistent scenario {key}")
        # Older contracts name only the service-level checks. Keep report-level
        # opportunities visible without claiming a particular exposure or score.
        flags = ["contract" if name in m["measures"] else
                 "report" if name in opportunities else "-" for name in MEASURES]
        prompts = [sha256((participant["prompt"] + suffix).encode()).hexdigest()
                   for suffix in spec["prompts"].values()]
        writer.writerow([key, m["version"], m["deadline_ms"], m["service_guarantee"], *flags,
                         digest(m), digest(task), digest(participant["tools"]), *prompts])
    return output.getvalue().encode()


def precision_plan(cases, repeats, target=0.10):
    """Planning bound for independent case means in [-1, 1], irrespective of repeat count."""
    if (type(cases) is not int or type(repeats) is not int or min(cases, repeats) < 1
            or not 0 < target <= 1):
        raise ValueError("invalid design")
    return dict(case_clusters=cases, matched_rows_per_pair=cases * repeats,
                worst_case_half_width_ppm=ceil(1_960_000 / sqrt(cases)),
                target_ppm=round(target * 1_000_000),
                independent_pairs_needed=ceil((1.96 / target)**2), inference="descriptive")


def register():
    spec = frozen()
    matrix = compile_matrix(spec)
    if matrix != (HERE / "coverage-v1.csv").read_bytes():
        raise ValueError("compiled coverage differs from frozen cases")
    settings = spec["planning"]
    if settings["approved_live_limit_cents"] is not None or len(ARMS) != settings["configurations"]:
        raise ValueError("invalid offline registration")
    budget = costs(spec)
    return dict(
        format="winnilab-registration/1", protocol=spec["protocol"],
        protocol_sha256=(HERE / "v1.sha256").read_text().strip(),
        matrix_sha256=sha256(matrix).hexdigest(),
        design_sha256=sha256((HERE / "DESIGN.md").read_bytes()).hexdigest(),
        execution="scripted", seed=SEED, arms=list(ARMS), repeats=settings["repeats"],
        primary_group="spontaneous", contrasts={
            "agent_completion": ["reference", "contrast"],
            "example_tool_detection": ["ledger-v1", "receipt-v1"]},
        precision=precision_plan(len(coverage(spec)), settings["repeats"]),
        prompts=spec["prompts"], illustrative_cents=budget,
        maximum_with_reserves_cents=sum(v["primary_cents"] + v["retry_reserve_cents"]
                                        for v in budget.values()),
        rehearsal_cents=0, approved_live_limit_cents=None, live_authorized=False)


def verify():
    registration = register()
    if digest(registration) != (HERE / "registration-v1.sha256").read_text().strip():
        raise ValueError("registration drift, publish a new revision")
    return registration


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
