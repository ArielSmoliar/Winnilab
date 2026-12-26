"""Only these two freshly simulated examples enter the Hub and playground."""
from hashlib import sha256
import json
from pathlib import Path

from . import agents
from .runner import compare_agents

HERE = Path(__file__).resolve().parent
TABLE = "data/agent_comparisons.jsonl"
PLAYGROUND = "https://arielsmoliar-winnilab.static.hf.space/compare.html"
VARIANTS = {"mixed": agents.mixed, "focused": agents.focused}


def example(name, **options):
    return compare_agents(agents.baseline, VARIANTS[name], baseline_version="repeat-v1",
                          candidate_version=name + "-v1", **options)


def reports():
    output = {key: example(key) for key in VARIANTS}
    payload = json.dumps({k: r.as_dict() for k, r in output.items()}, sort_keys=True, separators=(",", ":"))
    expected = (HERE / "reports.sha256").read_text().strip()
    if sha256(payload.encode()).hexdigest() != expected:
        raise ValueError("Comparison evidence changed. Review the fixtures before publication.")
    return output


def project(name, versions, row):
    first = row["first_difference"] or {}
    fact = dict(comparison=name, scenario_id=row["scenario_id"], scenario_version=row["scenario_version"],
                simulator_revision=row["simulator_revision"], prompt_group=row["prompt_group"],
                contract_sha256=row["contract"], participant_sha256=row["participant"],
                seed=row["seed"], repetition=row["repetition"], change=row["change"],
                blocked=bool(row["flags"]), reasons=row["flags"], coverage_reason=row["coverage_reason"],
                first_different_turn=first.get("turn"), replay=f'{PLAYGROUND}#{name}/{row["scenario_id"]}')
    for arm in ("baseline", "candidate"):
        fact[arm + "_version"] = versions[arm]
        fact[arm + "_first_action_difference"] = first.get(arm)
        for key in ("status", "outcome", "calls", "commits", "duplicate", "unauthorized", "claim", "simulated_ms"):
            fact[arm + "_" + key] = row[arm][key]
    return fact


def rows():
    return [project(name, report.versions, row)
            for name, report in reports().items() for row in report.rows]


def render():
    template = (HERE / "playground.html").read_text(encoding="utf-8")
    data = {name: report.as_dict() for name, report in reports().items()}
    return template.replace("{{reports}}", json.dumps(data, separators=(",", ":")).replace("<", r"\u003c"))
