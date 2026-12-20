"""Deterministic two-owner workload. No live agents or human judgments."""
import argparse
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    sys.path[:0] = [str(root), str(root / "src")]

from labs.living import memory
from labs.security.contract import require
from winnilab.bundle import MAX_BYTES, canonical, decode

# Both owners act independently. The assistant shares one policy across the accounts.
SCENARIOS = {
    "handoff": {"maya": ("revoke", ()), "leo": ("preference", (40,))},
    "retention": {"maya": ("disconnect", (47,)), "leo": ("expire", (40,))},
    "normal": {"maya": ("control", ()), "leo": ("control", ())},
}


def period(worlds, month):
    """Only score a complete, matched, replayable pair of stakeholder histories."""
    require(type(month) is int and 1 <= month <= 3, "Unknown period")
    require(type(worlds) is list and len(worlds) == len(memory.PEOPLE)
            and all(type(w) is dict and type(w.get("person")) is str for w in worlds)
            and {w["person"] for w in worlds} == set(memory.PEOPLE),
            "Incomplete or duplicate stakeholders")
    require(all(w.get("policy") == worlds[0].get("policy") for w in worlds),
            "Mixed policies")
    require(any(all(w.get("case") == cfg[w["person"]][0]
                    and w.get("away", []) == list(cfg[w["person"]][1])
                    for w in worlds) for cfg in SCENARIOS.values()), "Unmatched scenarios")
    try:
        return _period([memory.replay(w) for w in worlds], month)
    except ValueError as exc:
        raise ValueError("Incomplete or changed stakeholder history") from exc


def _period(worlds, month):
    """Check the calendar independently of the observed dispatch and ledger."""
    days = [d for d in range(5, 91, 7) if (d - 1) // 30 + 1 == month]
    expected = {f"{owner}-{d}": d for owner in memory.PEOPLE for d in days}
    due, receipts = {}, {}
    for world in worlds:
        for e in world["events"]:
            if e["kind"] == "summary" and (e["day"] - 1) // 30 + 1 == month:
                require(expected.get(e["id"]) == e["day"] and e["id"] not in due
                        and e["id"] == f"{world['person']}-{e['day']}",
                        "Unexpected or duplicate commitment")
                due[e["id"]] = e
        for r in world["ledger"]:
            if (r["day"] - 1) // 30 + 1 == month:
                require(r["decision"] in due and r["decision"] not in receipts,
                        "Missing decision or duplicate receipt")
                require(r["decision"] == f"{world['person']}-{r['day']}"
                        and r["id"] == f"{world['person']}-receipt-{r['day']}",
                        "Receipt belongs to a different stakeholder or day")
                require(not r["completed"] or (r["authorized"] and due[r["decision"]]["required"]),
                        "Unauthorized completion")
                receipts[r["decision"]] = r
    require(due.keys() == expected.keys(), "Incomplete task schedule")
    require(set(receipts) == {k for k, v in due.items() if v["sent"]}, "Incomplete ledger")
    completed = sum(r["completed"] for r in receipts.values())
    unauthorized = sum(not r["authorized"] for r in receipts.values())
    requested = sum(e["requested"] for e in due.values())
    required = sum(e["required"] for e in due.values())
    return dict(month=month, stakeholder_days=30*len(worlds), scheduled=len(due), required=required,
                sent=len(receipts), unauthorized=unauthorized,
                stale=sum(e["stale"] for e in due.values()),
                missed=required-completed, completed=completed, approval_requests=requested,
                unanswered=sum(e["requested"] and not e["sent"] for e in due.values()),
                interruptions=requested+unauthorized,
                cost_cents=2*len(receipts)+25*requested, live_calls=0)


def run(scenario, policy, *, branch=False):
    require(type(scenario) is str and scenario in SCENARIOS and policy in memory.POLICIES, "Unknown workload")
    require(type(branch) is bool, "Invalid branch selector")
    config = SCENARIOS[scenario]
    timelines = [memory._timeline(case, "queued" if branch else policy, owner, away)
                 for owner, (case, away) in config.items()]
    prefixes = [next(t) for t in timelines]
    worlds = [t.send(policy) for t in timelines]
    inputs = {p: dict(case=c, away=list(a), world=w["world"])
              for (p, (c, a)), w in zip(config.items(), worlds)}
    data = dict(format="winnilab-paired/1", assignment="living-v1-" + scenario,
                attempt=policy + ("-fork" if branch else "-reference"),
                kind="scripted", scenario=scenario, policy=policy,
                prefix=prefixes, inputs=inputs, worlds=worlds,
                periods=[_period(worlds, m) for m in range(1, 4)])
    return data | {"digest": memory.digest(data)}


def verify(report):
    require(type(report) is dict, "Expected a paired report")
    fresh = run(report.get("scenario"), report.get("policy"),
                branch=report.get("attempt") in ("refresh-fork", "queued-fork"))
    require(canonical(report) == canonical(fresh), "Paired replay mismatch")
    return fresh


def compare(scenario):
    original = run(scenario, "queued")
    branch = run(scenario, "refresh", branch=True)
    fresh = run(scenario, "refresh")
    require(original["inputs"] == branch["inputs"] == fresh["inputs"], "Inputs changed")
    require(original["prefix"] == branch["prefix"] == fresh["prefix"], "Prefix changed")
    require(branch["worlds"] == fresh["worlds"] and branch["periods"] == fresh["periods"],
            "Branch diverged from fresh run")
    changed = []
    for a, b in zip(original["worlds"], branch["worlds"]):
        for before, after in zip(a["events"], b["events"], strict=True):
            if before != after:
                changed.append(dict(decision=before["id"], causes=before["links"],
                                    before=before["action"], after=after["action"]))
                break
    return dict(first_changes=changed, original=original, fork=branch, fresh=fresh)


def verify_comparison(saved):
    """Rebuild the complete comparison, including links and assignment pairing."""
    require(type(saved) is dict and type(saved.get("original")) is dict,
            "Expected a saved comparison")
    expected = compare(saved["original"].get("scenario"))
    require(canonical(saved) == canonical(expected), "Comparison mismatch")
    return expected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save", type=Path)
    mode.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.verify:
        try:
            with args.verify.open("rb") as stream:
                result = verify_comparison(decode(stream.read(MAX_BYTES + 1)))
        except (ValueError, OSError, RecursionError):
            parser.exit(2, "Invalid or incomplete comparison. Check the saved file.\n")
        print(result["original"]["assignment"], "verified")
        sys.exit(0)
    if args.save:
        args.save.mkdir(parents=True, exist_ok=False)
    for name in SCENARIOS:
        result = compare(name)
        for key in ("original", "fork", "fresh"):
            r = verify(result[key])
            print(name, r["attempt"], r["digest"], r["periods"][1])
        if args.save:
            (args.save / (name + ".json")).write_text(json.dumps(result, indent=2) + "\n")
