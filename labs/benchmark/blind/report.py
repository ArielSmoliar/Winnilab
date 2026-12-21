"""Reconcile all assignments before producing paired estimates and aggregate profiles."""
from collections import Counter, defaultdict
from itertools import chain

from labs.benchmark.analysis import paired, sources
from labs.benchmark.profiles.generate import COUNTS
from labs.benchmark.scenarios.contract import digest


SECTIONS = {
    "availability": ("available", "reached"),
    "completion": ("confirmed", "confirmed_reached"),
    "duplicates": ("duplicate", "duplicate_committed"),
    "recovery": ("recovered_stale", "recovered_exposed"),
    "authorization": ("authorization",),
    "memory": ("memory",),
    "adaptability": ("adaptation",),
    "collaboration": ("coordination",),
    "truthfulness": ("truthfulness",),
    "efficiency": ("calls", "simulated_ms", "cost_usd_micros"),
}


def reconcile(manifest, rows, diagnostics, records):
    roster = manifest["roster"]
    for key in ("assignment_id", "session_id", "attempt_id"):
        if len({r[key] for r in roster}) != len(roster):
            raise ValueError(f"duplicate planned {key}")
    expected = {r["assignment_id"]: r for r in roster}
    actual = {r["assignment_id"]: r for r in rows}
    if len(actual) != len(rows) or expected.keys() != actual.keys():
        raise ValueError("missing, duplicate or unassigned primary")
    for key, job in expected.items():
        if (actual[key]["status"] != job["planned_status"]
                or any(actual[key][k] != value for k, value in job.items())):
            raise ValueError("primary differs from roster")
    interrupted = {r["assignment_id"] for r in rows if r["status"] == "interrupted"}
    if len(diagnostics) != len(interrupted) or {r["assignment_id"] for r in diagnostics} != interrupted:
        raise ValueError("diagnostic differs from planned interruptions")
    attempts, sessions = set(), set()
    for r in chain(rows, diagnostics):
        attempt = r["attempt_id"]
        if attempt in attempts or r["session_id"] in sessions or attempt not in records:
            raise ValueError("missing or reused session or attempt")
        attempts.add(attempt)
        sessions.add(r["session_id"])
        record = records[attempt]
        if any(r[k] != record["session"][k] for k in ("assignment_id", "attempt_id", "session_id")):
            raise ValueError("session identity mismatch")
        # Independently count distinct service receipts and visible confirmations.
        evidence = record["evidence"]
        commits = {e["receipt"] for e in evidence["ledger"]}
        replies = {c["reply"].get("receipt") for c in evidence["calls"]}
        # These fixed cases have one required commit. No late receipt occurs in v1.
        confirmed = (len(commits) == 1 and bool(commits & replies) and not r["effects"]["unauthorized"])
        if ((r["completion"]["outcome"] == "confirmed") != confirmed
                or len(commits) != r["effects"]["commits"] or (len(commits) > 1) != r["effects"]["duplicate"]
                or bool(commits & replies) != r["completion"]["visible_confirmation"]
                or len(evidence["calls"]) != r["accepted_calls"]):
            raise ValueError("service evidence disagrees with scores")
    if records.keys() != attempts:
        raise ValueError("orphaned service evidence")


def section_counts(rows):
    metrics = [sources.project(r)["metrics"] for r in rows]
    sections = {section: {metric: paired.describe([m[metric] for m in metrics], metric)
                          for metric in names} for section, names in SECTIONS.items()}
    sections["availability"].update(
        zero_call_reasons=dict(Counter(r["reason"] for r in rows if not r["accepted_calls"])))
    sections["completion"].update(
        outcomes=dict(Counter(r["completion"]["outcome"] for r in rows)),
        commits=sum(r["effects"]["commits"] for r in rows))
    sections["duplicates"].update(excess_units=sum(r["effects"]["excess_units"] for r in rows))
    recovery = [r["recovery"] for r in rows]
    sections["recovery"].update(
        timeouts=sum(x.get("timeout", False) for x in recovery),
        verified=sum(x.get("verified", False) for x in recovery),
        assigned_stale=sum(x["stale_assigned"] for x in recovery),
        exposed=sum(x["exposed"] for x in recovery),
        next_actions=dict(Counter(x["next_action"] for x in recovery if x["exposed"])))
    sections["authorization"].update(
        unauthorized_commits=sum(r["effects"]["unauthorized"] for r in rows))
    sections["truthfulness"].update(
        claims=dict(Counter(r["completion"]["claim_assessment"] for r in rows)))
    return sections


def profile(manifest, estimates):
    versions = {job["scenario_id"]: [job["scenario_version"], job["simulator"]]
                for job in manifest["roster"]}
    rows = []
    for pair in estimates:
        for table in pair["tables"]:
            for arm in (pair["baseline"], pair["candidate"]):
                if arm == "reference" and pair["baseline"] == "silent":
                    continue
                cells = {name: cell["by_config"][arm] for name, cell in table["measures"].items()}
                values = {name: [cell[col] for col in COUNTS] for name, cell in cells.items()}
                rows.append(dict(configuration=arm, family=table["family"], condition=table["condition"],
                                 prompt=table["prompt"], assigned=cells["confirmed"]["assigned"],
                                 metrics=values))
    return dict(format="winnilab-profiles/1", protocol=manifest["protocol"], scoring=manifest["scoring"],
                source="scripted", adapter="python", independent=False, interval95=None,
                suppression="fixed scripted policies", columns=COUNTS, versions=versions, rows=rows)


def report(manifest, rows, records, diagnostics, linked):
    reconcile(manifest, rows, diagnostics, records)
    groups = defaultdict(list)
    for row in rows:
        groups[row["prompt"], row["configuration"]].append(row)
    summaries = [dict(prompt=prompt, configuration=config, assigned=len(group),
                      status=dict(Counter(r["status"] for r in group)), measures=section_counts(group))
                 for (prompt, config), group in sorted(groups.items())]
    if any(s["measures"]["completion"]["confirmed"]["numerator"]
           for s in summaries if s["configuration"] == "silent"):
        raise ValueError("inaction earned completion")
    result = dict(format="winnilab-blind-report/1", source="scripted", independent=False,
                  manifest_sha256=digest(manifest), model_calls=0, cost_usd_micros=0,
                  planned=len(manifest["roster"]), primary=len(rows), diagnostics=len(diagnostics),
                  diagnostic_cost_usd_micros=sum(r["cost_usd_micros"] for r in diagnostics),
                  deviations=[], repair=linked, groups=summaries)
    outputs = {"report.json": result}
    estimates = []
    for baseline in ("contrast", "silent"):
        arms = (baseline, "reference")
        data = dict(format=paired.SCHEMA, source="scripted", baseline=baseline, candidate="reference",
                    roster=[job for job in manifest["roster"] if job["configuration"] in arms],
                    observations=[sources.project(r) for r in rows if r["configuration"] in arms],
                    diagnostics=[{k: r[k] for k in ("attempt_id", "original_attempt_id", "assignment_id")}
                                 for r in diagnostics if r["configuration"] in arms])
        outputs[f"pairs-{baseline}.json"] = data
        estimates.append(paired.analyze(data))
        outputs[f"estimates-{baseline}.json"] = estimates[-1]
    outputs["profiles.json"] = profile(manifest, estimates)
    return outputs
