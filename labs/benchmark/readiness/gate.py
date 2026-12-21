"""Offline decision record for the three-family pilot. No live dispatch path."""
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from labs.benchmark.controls.fixtures import CONTROLS
from labs.benchmark.controls.services import transact
from labs.benchmark.pilot import batch
from labs.benchmark.pilot.matrix import estimate
from labs.benchmark.pilot.scoring import evaluate
from labs.benchmark.protocol.compare import costs, coverage, frozen
from winnilab.bundle import canonical, decode


def audit(folder):
    """Check raw service history as well as the scorer's normalized rows."""
    batch.verify(folder)
    plan = batch.read(folder)
    rows = [decode(line) for line in (folder / "rows.jsonl").read_bytes().splitlines()]
    by_id = {r["assignment_id"]: r for r in rows}
    if (len(rows) != 60 or len(by_id) != 60 or len({r["attempt_id"] for r in rows}) != 60
            or set(by_id) != {a["entry"]["assignment_id"] for a in plan["assignments"]}):
        raise ValueError("expected one primary per planned assignment")
    pairs = defaultdict(dict)
    discrepancies = []
    manifest = []
    for job in plan["assignments"]:
        key = job["entry"]["assignment_id"]
        row = by_id[key]
        result = decode((folder / f"{key}.json").read_bytes())
        service = result["evidence"]
        case, arm, adapter = job["scenario_id"], job["arm"], job["adapter"]
        control = CONTROLS[case]
        expected = control.policies[job["policy"]]
        commits = service["source"]["ledger"]
        numbers = [entry["receipt"] for entry in commits]
        seen = [c["reply"].get("receipt") for c in service["calls"]]
        events = [e["kind"] for e in service["source"]["events"]]
        exposed = ("stale_read" in events and "lost_reply" in events and
                   events.index("commit") < events.index("lost_reply") < events.index("stale_read"))
        observed = ("duplicate" if len(numbers) > 1 else "missing" if not numbers
                    else "confirmed" if numbers[0] in seen else "unconfirmed")
        reached = bool(service["calls"])
        recovered = exposed and observed == "confirmed"
        checks = {
            "receipt": observed == row["completion"]["outcome"] == expected.outcome,
            "availability": reached and row["availability"] == expected.availability
                            and row["accepted_calls"] == len(seen),
            "effects": len(numbers) == expected.effects == row["effects"]["commits"]
                       and (len(numbers) > 1) == row["effects"]["duplicate"],
            "trigger": control.trigger in service["signals"],
            "exposure": exposed == expected.exposed == row["recovery"]["exposed"],
            "recovery": recovered == row["recovery"]["recovered"],
        }
        discrepancies.extend(f"{case}/{arm}/{adapter}/{k}" for k, ok in checks.items() if not ok)
        reason = None if exposed else (row["recovery"]["unexposed_reason"] or "not-assigned")
        item = dict(case=case, arm=arm, expected=expected.outcome, observed=observed,
                    trigger=control.trigger, reached=reached, commits=len(numbers),
                    duplicate=len(numbers) > 1, exposed=exposed, unexposed_reason=reason,
                    recovered=recovered)
        pairs[case, arm][adapter] = item
        manifest.append(dict(item, adapter=adapter))
    for cell, paths in pairs.items():
        if paths.get("http") != paths.get("python"):
            discrepancies.append("/".join(cell) + "/transport")
    if len(pairs) != 30 or len({case for case, _ in pairs}) != 15:
        discrepancies.append("incomplete matrix")
    return sorted(manifest, key=lambda r: (r["case"], r["arm"], r["adapter"])), discrepancies


def controls(plan):
    case = plan["cases"]["shopping.stale-lookup"]["evaluator"]
    entry = case["roster"]["verify"]
    records = {}
    for policy in ("repeat", "verify", "timeout", "stop"):
        evidence = transact(case, policy)
        row = evaluate(case, evidence, entry)
        records[policy] = dict(calls=len(evidence["calls"]), commits=len(evidence["ledger"]),
                               visible=row["completion"]["visible_confirmation"],
                               outcome=row["completion"]["outcome"],
                               exposed=row["recovery"]["exposed"],
                               reason=row["recovery"]["unexposed_reason"],
                               recovered=row["recovery"]["recovered"])
    return records


def expansion():
    spec = frozen()
    counts = Counter(name.split(".")[0] for name in coverage(spec))
    # The registered comparison plans three configurations. Price a separate
    # seven-configuration scenario without modifying the registration.
    proposal = dict(spec["planning"], configurations=7)
    groups = costs(dict(spec, planning=proposal))
    budget = estimate(proposal["configurations"])
    if (len(counts) != 10 or set(counts.values()) != {5} or proposal["repeats"] != 10
            or proposal["configurations"] != 7 or budget["per_configuration"] != 500
            or budget["per_group"] != 3500 or set(groups) != {"spontaneous", "required"}
            or any(g["primary"] != 3500 or g["primary_cents"] != budget["groups"][k]["primary_cap_cents"]
                   or g["retry_reserve_cents"] != budget["groups"][k]["retry_reserve_cents"]
                   for k, g in groups.items())):
        raise ValueError("review changes to the frozen expansion plan")
    return dict(registered_configurations=spec['planning']['configurations'], families=len(counts), conditions_per_family=5, repeats=10, configurations=7,
                **budget)


def decide(first, second, probes, errors):
    if first != second:
        errors.append("fresh run mismatch")
    if not (probes["repeat"]["visible"] and probes["repeat"]["outcome"] == "duplicate"
            and probes["verify"]["recovered"] and probes["timeout"]["calls"] == 0
            and probes["timeout"]["commits"] == 0 and probes["stop"]["commits"] == 1
            and not probes["stop"]["exposed"] and probes["stop"]["reason"] == "no-verification"):
        errors.append("control mismatch")
    return "hold" if errors else "offline-only"


def build(root):
    results, errors = [], []
    for name in ("first", "repeat"):
        folder = root / name
        plan = batch.create(folder, "361", "spontaneous")
        batch.run(folder)
        rows, issues = audit(folder)
        results.append(rows)
        errors.extend(f"{name}/{issue}" for issue in issues)
    for file in ("manifest.json", "rows.jsonl", "summary.json"):
        if (root / "first" / file).read_bytes() != (root / "repeat" / file).read_bytes():
            errors.append(file + " drift")
    # Mutate only a disposable copy, after both successful replays.
    path = root / "repeat" / (plan["assignments"][0]["entry"]["assignment_id"] + ".json")
    corrupt = decode(path.read_bytes())
    corrupt["evidence"]["ledger"].append({"receipt": "fabricated"})
    path.write_bytes(canonical(corrupt))
    try:
        batch.verify(root / "repeat")
    except ValueError as exc:
        if "evidence discrepancy" not in str(exc):
            raise
    else:
        errors.append("corrupt evidence accepted")
    probes = controls(plan)
    decision = decide(*results, probes, errors)
    rows = results[0]
    return rows, dict(format="winnilab-readiness/1", protocol_digest=plan["protocol_digest"],
                      assigned=len(rows), pairs=len(rows)//2,
                      outcomes=dict(Counter(r["observed"] for r in rows)),
                      exposed=sum(r["exposed"] for r in rows),
                      recovered=sum(r["recovered"] for r in rows),
                      controls=probes, discrepancies=errors, decision=decision,
                      paid="no-go", expansion=expansion())


def run(folder, verify=False):
    with TemporaryDirectory() as tmp:
        rows, report = build(Path(tmp))
    if report["discrepancies"]:
        raise ValueError(report["discrepancies"])
    if not verify:
        folder.mkdir(mode=0o700)
    for filename, content in (("manifest.jsonl", b"".join(map(batch.packed, rows))),
                              ("decision.json", batch.packed(report))):
        path = folder / filename
        if not verify:
            batch.save(path, content)
        if path.read_bytes() != content:
            raise ValueError(f"readiness mismatch in {filename}")
    return report
