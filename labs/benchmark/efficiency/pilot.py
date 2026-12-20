"""Join the runner's dispatch journal to confirmed service outcomes."""
from winnilab.bundle import canonical, decode

from labs.benchmark.pilot import batch
from labs.benchmark.pilot.scoring import diagnostic, evaluate
from labs.benchmark.protocol.compare import retry_eligible
from .report import report


def journal(folder):
    plan = batch.read(folder)
    assignments, attempts = [], []
    keys = {a["entry"]["assignment_id"] for a in plan["assignments"]}
    for suffix in ("retry", "elapsed", "failure", "stop", "started", "json"):
        for file in folder.glob("*." + suffix):
            if file.stem not in keys and file.name not in {"manifest.json", "summary.json"}:
                raise ValueError("unassigned journal file")
    if batch.summary(folder, plan)["complete"] == len(keys):
        batch.verify(folder)
    for a in plan["assignments"]:
        entry = a["entry"]
        key = entry["assignment_id"]
        family, condition = a["scenario_id"].split(".")
        identity = dict(assignment_id=key, attempt_id=entry["attempt_id"])
        assignment = dict(**identity, family=family, condition=condition,
                          configuration=entry["configuration_id"], outcome=None)
        assignments.append(assignment)
        started = folder / f"{key}.started"
        records = {f.suffix: f for f in folder.glob(key + ".*")}
        if not started.exists():
            if records:
                raise ValueError("unstarted attempt with evidence")
            continue
        if started.read_bytes() != canonical(entry):
            raise ValueError("dispatch identity mismatch")
        row = dict(**identity, original_attempt_id=None, wall_us=None, simulated_ms=None,
                   service_calls=None, model_turns=None, tokens=None, currency="USD",
                   pricing_revision=None, basis="unknown", cost_usd_micros=None)
        if ".elapsed" in records:
            timing = decode(records[".elapsed"].read_bytes())
            if timing != dict(**identity, wall_us=timing["wall_us"]):
                raise ValueError("clock identity mismatch")
            row["wall_us"] = timing["wall_us"]
        attempts.append(row)
        if ".json" in records:
            if records.keys() & {".retry", ".failure", ".stop"}:
                raise ValueError("conflicting primary evidence")
            result = batch.execute(plan, a, replay=True)
            if canonical(result) != records[".json"].read_bytes():
                raise ValueError("changed primary evidence")
            evidence = result["evidence"]
            case = plan["cases"][a["scenario_id"]]["evaluator"]
            assignment["outcome"] = evaluate(case, evidence, entry)["completion"]["outcome"]
            usage = result["usage"]
            row.update(simulated_ms=max(c["at_ms"] for c in evidence["calls"]),
                       service_calls=usage["service_calls"], model_turns=usage["model_calls"],
                       tokens=0, pricing_revision="offline-script/1", basis="measured",
                       cost_usd_micros=usage["cost_cents"] * 10000)
        elif ".failure" in records or ".retry" in records:
            failure = decode(records[".failure"].read_bytes())
            if (failure["entry"] != entry or records[".stop"].read_text() != "provider-timeout"
                    or not retry_eligible(failure["first"]) or failure["first"]["error"] != "provider-timeout"):
                raise ValueError("invalid failure record")
            assignment.update(outcome="provider-timeout", retry_eligible=True)
            row.update(service_calls=0)
            if ".retry" in records:
                retry = decode(records[".retry"].read_bytes())
                checked = diagnostic(entry, failure["first"], retry["attempt_id"], retry["cost_cents"])
                if canonical(checked) != records[".retry"].read_bytes():
                    raise ValueError("diagnostic identity mismatch")
                attempts.append(dict(row, original_attempt_id=entry["attempt_id"],
                                     attempt_id=retry["attempt_id"], service_calls=None, wall_us=None,
                                     basis="estimated", pricing_revision="declared-retry-cents/1",
                                     cost_usd_micros=retry["cost_cents"] * 10000))
    return report(assignments, attempts)
