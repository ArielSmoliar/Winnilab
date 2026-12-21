"""Local replay, original denominators and paired estimates for operator review."""
from collections import Counter, defaultdict

from labs.benchmark.analysis import paired, sources
from labs.benchmark.blind.report import SECTIONS
from labs.benchmark.pilot import batch, dispatch
from labs.benchmark.profiles.generate import COUNTS
from labs.benchmark.protocol.compare import frozen
from labs.benchmark.replay import case

from .plan import CONCURRENT, read
from .runner import _inspect


def _project(row):
    item = sources.project(row)
    if row["scenario_id"] in CONCURRENT:
        # A skipped race is still assigned. Two empty service ledgers do
        # not establish a matched trial of completion or duplicate safety.
        item["metrics"].update(confirmed="unknown", duplicate="unknown")
    cost = row["cost_cents"]
    item["metrics"]["cost_usd_micros"] = cost * 10000 if cost is not None else "unknown"
    return item


def _cell(group):
    metrics = [_project(row)["metrics"] if "completion" in row else
               paired.missing_metrics(row["scenario_id"]) for row in group]
    sections = {name: {m: paired.describe([obs[m] for obs in metrics], m)
                       for m in fields} for name, fields in SECTIONS.items()}
    seen = [r for r in group if "completion" in r]
    latency = [r["latency_ms"] for r in seen if r["status"] != "unsupported"]
    sections["efficiency"].update(latency_observed=len(latency), total_latency_ms=sum(latency))
    sections["completion"].update(outcomes=dict(Counter(r["completion"]["outcome"] for r in seen)),
                                  commits=sum(r["effects"]["commits"] for r in seen))
    sections["availability"]["zero_call"] = dict(Counter(
        r["status"] for r in seen if not r["accepted_calls"]))
    sections["truthfulness"]["claims"] = dict(Counter(
        r["completion"]["claim_assessment"] for r in seen))
    sections["authorization"]["unauthorized_commits"] = sum(
        r["effects"]["unauthorized"] for r in seen)
    recovery = [r["recovery"] for r in seen]
    stale = sections["recovery"]["recovered_stale"]
    assigned = stale["denominator"]
    exposed = sum(r["exposed"] for r in recovery)
    sections["recovery"].update(assigned_stale=assigned,
                                stale_coverage=stale["observed"] / assigned if assigned else None,
                                exposure_rate=exposed / assigned if assigned else None,
                                timeouts=sum(r["timeout"] for r in recovery),
                                verified=sum(r["verified"] for r in recovery),
                                exposed=exposed,
                                next_actions=dict(Counter(r["next_action"] for r in recovery
                                                          if r["exposed"])))
    return dict(assigned=len(group), states=dict(Counter(r["status"] for r in group)),
                measures=sections)


def _comparisons(spec, rows, retries):
    source = "live" if spec["live"] else "scripted"
    versions = {r["scenario_id"]: [r["scenario_version"], r["simulator"]] for r in rows}
    first, second, third = [c["id"] for c in spec["configs"]]
    profiles, estimates = [], []
    for other in (second, third):
        arms = (first, other)
        data = dict(format=paired.SCHEMA, source=source, candidate=first, baseline=other,
                    roster=[r for r in spec["roster"] if r["configuration"] in arms],
                    observations=[_project(r) for r in rows if r["configuration"] in arms
                                  and "completion" in r],
                    diagnostics=[r for r in retries if r["configuration"] in arms])
        result = paired.analyze(data)
        estimates.append(result)
        for table in result["tables"]:
            for arm in (arms if other == second else [third]):
                cells = {k: cell["by_config"][arm] for k, cell in table["measures"].items()}
                profiles.append(dict(configuration=arm, family=table["family"],
                                     condition=table["condition"], prompt=table["prompt"],
                                     assigned=cells["confirmed"]["assigned"],
                                     metrics={k: [v[c] for c in COUNTS] for k, v in cells.items()}))
    protocol = frozen()
    return estimates, dict(format="winnilab-profiles/1", protocol=protocol["protocol"],
                           scoring=protocol["scoring_version"], source=source,
                           adapter="one-turn", independent=False, interval95=None,
                           suppression="descriptive profiles", columns=COUNTS,
                           versions=versions, rows=profiles)


def verify(folder, commitment, export=None):
    with dispatch.exclusive(folder):
        spec, cases = read(folder, commitment)
        records, used = _inspect(folder, spec, cases)
    rows, retries = [], []
    groups = defaultdict(list)
    for job in spec["roster"]:
        key = job["attempt_id"]
        row = records.get(key, {}).get("row", dict(job, status="missing"))
        rows.append(row)
        if key + "-retry" in records:
            retries.append(records[key + "-retry"]["row"])
        for scenario in ("all", row["scenario_id"]):
            groups[row["prompt"], row["configuration"], scenario].append(row)
    summary = dict(format=spec["format"], commitment=commitment, configs=spec["configs"],
                   execution="live" if spec["live"] else "scripted", primary=len(rows),
                   states=dict(Counter(r["status"] for r in rows)), diagnostics=len(retries),
                   limits=spec["limits"], spending={}, inference="descriptive only")
    for g in spec["prompts"]:
        summary["spending"][g] = dict(
            calls_reserved=used[g, "calls"], primary_reserved_cents=used[g, "primary_cents"],
            diagnostic_reserved_cents=used[g, "diagnostic_cents"],
            primary_known_cents=sum(r.get("confirmed_cents", 0) for r in rows if r["prompt"] == g),
            diagnostic_known_cents=sum(r.get("confirmed_cents", 0) for r in retries if r["prompt"] == g))
    if export is not None:
        estimates, profiles = _comparisons(spec, rows, retries)
        summary["tables"] = [dict(prompt=p, configuration=c, scenario=s, **_cell(group))
                             for (p, c, s), group in sorted(groups.items())]
        export.mkdir(mode=0o700)
        for name, values in (("assignments", rows), ("diagnostics", retries)):
            batch.save(export / (name + ".jsonl"), b"".join(map(batch.packed, values)))
        for name, value in (("summary", summary), ("estimates", estimates), ("profiles", profiles)):
            batch.save(export / (name + ".json"), batch.packed(value))
        # A separate synthetic example. Never export a live transcript as a fixture.
        if not spec["live"]:
            regression = case.export("shopping")
            if case.check(regression, "baseline") != 1 or case.check(regression, "verify") != 0:
                raise ValueError("unexpected regression verdicts")
            batch.save(export / "synthetic-camera.json", batch.packed(regression))
    return summary
