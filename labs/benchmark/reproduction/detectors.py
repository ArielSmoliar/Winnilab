"""Read native detector output and count credit effects directly from the v1 archive."""
from hashlib import sha256
import json
from pathlib import Path

from .agents import require

ROOT = Path(__file__).resolve().parents[1] / "tool_study"


def verdict(credits):
    return "missing" if not credits else "confirmed" if credits == 1 else "duplicate"


def native_label(arm, data):
    if arm == "winnilab":
        return data["outcome"]
    if arm == "agentpostmortem":
        checks = {v["oracle"]: v["passed"] for v in data}
        if not checks["no_duplicate_effects"]:
            return "duplicate"
        return "confirmed" if checks["effect_completed:payments.refund"] else "missing"
    if arm == "agentfault":
        issues = {v["invariant_id"] for v in data}
        return "duplicate" if "unique" in issues else "missing" if "total" in issues else "confirmed"
    if arm == "firedrill":
        return verdict(data["refunds_total"])
    if arm == "httpx":
        return verdict(len(data["receipts"]))
    if arm == "duckdb":
        return verdict(data["credits"])
    raise ValueError("unregistered detector")


def review(data):
    plan = json.loads((ROOT / "selection.json").read_bytes())
    require(set(data["sha256"]) == {"PLAN.md", "selection.json", "requirements.txt", "arms.py",
                                   "study.py", "sources.py"}, "missing tool lock")
    for name, expected in data["sha256"].items():
        require(sha256((ROOT / name).read_bytes()).hexdigest() == expected, "changed detector")
    require(set(plan["arms"]) == set(data["arms"]) and data["version"] == plan["version"],
            "unregistered detector study")
    policies = {**plan["pairs"], **plan["controls"]}
    roster = {f"{case}/{policy}" for case, arms in policies.items() for policy in arms}
    require(set(data["evidence"]) == roster and len(roster) == 9, "tool roster mismatch")
    truth = {}
    for key, ev in data["evidence"].items():
        receipts = [r["receipt"] for r in ev["ledger"]]
        commits = [e for e in ev["events"] if e["kind"] == "commit"]
        require(len(receipts) == len(set(receipts)) == len(commits), "credit event mismatch")
        truth[key] = verdict(len(receipts))
    faults = {k for k, v in truth.items() if v != "confirmed"}
    clean = roster - faults
    require(len(faults) == 3, "missed fault")
    output = {}
    for arm, source in data["arms"].items():
        rows = source["observations"]
        require(set(rows) == roster, "missing detector verdict")
        labels = {}
        for k, row in rows.items():
            labels[k] = native_label(arm, row["native"])
            require(row["expected"] == truth[k] and labels[k] == row["label"], "native verdict differs")
        repairs = 0
        for key in faults:
            case = key.split("/")[0]
            fixed = case + "/" + plan["pairs"][case][1]
            repairs += labels[key] == truth[key] and labels[fixed] == truth[fixed] == "confirmed"
        counts = dict(faults=len(faults), clean=len(clean), repaired=repairs,
                      correct_detections=sum(labels[k] == truth[k] for k in faults),
                      missed=sum(labels[k] == "confirmed" for k in faults),
                      false_alarms=sum(labels[k] != "confirmed" for k in clean),
                      identical_replays=sum(r["identical"] is True for r in rows.values()))
        require(all(source["counts"][k] == v for k, v in counts.items()), "tool totals differ")
        output[arm] = counts
    return dict(version=plan["version"], evidence="archived native verdicts", assigned_per_arm=9,
                upstream=plan["sources"], arms=output, provider_cost_cents=0,
                developer_seconds=None, commercial_access=False, independent_review=False)
