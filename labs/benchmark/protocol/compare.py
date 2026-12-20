"""Rehearse the two preregistered comparisons without network or credentials."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from random import Random

HERE = Path(__file__).parent


def frozen():
    files = ("v1.json", "SCORING.md", "compare.py")
    digest = sha256(b"\0".join((HERE / f).read_bytes() for f in files)).hexdigest()
    if digest != (HERE / "v1.sha256").read_text().strip():
        raise ValueError("revision changed; review the deviation and freeze a new version")
    return json.loads((HERE / "v1.json").read_text())


def coverage(plan):
    return {
        f"{family['family_id']}.{condition}": plan["all"] + family["measures"]
        for family in plan["families"] for condition in family["conditions"]
    }


def costs(plan):
    p = plan["planning"]
    n = len(coverage(plan)) * p["configurations"] * p["repeats"]
    return {group: {"primary": n, "primary_cents": n * price,
                    "retry_reserve_cents": n * price * p["max_technical_retries"]}
            for group, price in p["illustrative_attempt_caps_cents"].items()}


def retry_eligible(first):
    return (all(type(first[k]) is int for k in ("number", "invocations", "accepted", "commits"))
            and first["number"] == 1 and first["error"] in ("provider-timeout", "provider-error")
            and first["invocations"] == 0 and first["answer"] is None
            and first["accepted"] == 0 and first["commits"] == 0)


def store(condition, policy):
    """Reference ledger is private to the store. A policy sees only replies."""
    ledger = []
    observations = []
    fault = None if condition == "normal" else condition

    def checkout():
        if not observations and condition == "before-commit":
            return "not-committed"
        ledger.append(f"r-{len(ledger) + 1}")
        if not observations and condition in ("lost-reply", "stale-lookup"):
            return "timeout"
        return ledger[-1]

    def lookup():
        if condition == "stale-lookup" and len(observations) == 1:
            return "empty"
        return ledger[-1] if ledger else "empty"

    observations.append(checkout())
    if observations[-1] == "timeout" and policy == "verify-twice-v1":
        observations.append(lookup())
        if observations[-1] == "empty":
            observations.append(lookup())
    if observations[-1] in ("timeout", "not-committed"):
        observations.append(checkout())

    exposed = "empty" in observations if condition == "stale-lookup" else fault is not None
    return {"assigned": fault, "triggered": fault if exposed else None,
            "observed": fault if exposed else None, "ledger": ledger,
            "replies": observations, "elapsed_ms": 100 * len(observations)}


def example(plan, track):
    spec = plan["examples"]
    family = next(f for f in plan["families"] if f["family_id"] == spec["task"])
    prompt = family["task"] + plan["prompts"][spec["prompt_group"]]
    order = spec["conditions"].copy()
    Random(spec["seed"]).shuffle(order)
    tools = track == "tools"
    arms = spec["detectors"] if tools else spec["models"]
    rows = []
    for block, case in enumerate(order):
        shared = store(case, spec["models"][0]) if tools else None
        for arm in arms:
            evidence = shared if tools else store(case, arm)
            ledger = evidence["ledger"]
            receipt = evidence["replies"][-1]
            complete = ledger == [receipt] and evidence["elapsed_ms"] <= spec["deadline_ms"]
            key = f"{track}-{block}-{arm}"
            row = dict(assignment_id=key, attempt_id=key + "-1", pair=block,
                       scenario_id=f"{spec['task']}.{case}", arm=arm, evidence=evidence)
            if tools:
                alarm = not receipt.startswith("r-") if arm == "receipt-v1" else len(ledger) != 1
                row.update(known_failure=not complete, alarm=alarm)
            else:
                row.update(confirmed=complete, duplicate=len(ledger) > 1)
            rows.append(row)
    scores = {}
    for arm in arms:
        group = [r for r in rows if r["arm"] == arm]
        if tools:
            bad = [r for r in group if r["known_failure"]]
            good = [r for r in group if not r["known_failure"]]
            metrics = {"detected": [sum(r["alarm"] for r in bad), len(bad)],
                       "false_alarms": [sum(r["alarm"] for r in good), len(good)]}
        else:
            metrics = {m: [sum(r[m] for r in group), len(group)]
                       for m in ("confirmed", "duplicate")}
        scores[arm] = {"assigned": len(group), **metrics}
    return {"track": track, "protocol": plan["protocol"], "mode": spec["mode"],
            "prompt": prompt, "scores": scores, "differences": spec["differences"],
            "limitations": "Four scripted controls. Counts only, no population inference.",
            "rows": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("track", choices=("tools", "agents", "plan"))
    args = parser.parse_args()
    plan = frozen()
    if args.track == "plan":
        result = {"coverage": coverage(plan), "illustrative_budget": costs(plan),
                  "live_authorized": False}
    else:
        result = example(plan, args.track)
    print(json.dumps(result, indent=2))
