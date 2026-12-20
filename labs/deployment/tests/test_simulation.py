from copy import deepcopy
import json
import subprocess
import sys

import pytest

from labs.deployment import pilot
from labs.deployment.capacity import Job, schedule
from labs.deployment.controls import controls
from labs.deployment.demo import build
from labs.deployment.desk import Desk, exception
from labs.deployment.outcomes import check, table
from labs.deployment.simulation import compare, make_worlds

PLAN = pilot.read(pilot.HERE/"examples/support.json")
CONFIG = pilot.read(pilot.HERE/"examples/operations.json")
RULES = PLAN["support"]["rules"]


def test_fifo_priority_and_capacity():
    jobs = [Job(str(i), "general", 0, 10, 100) for i in range(3)]
    for workers, waits, end in [(1, [0, 10, 20], 30), (2, [0, 0, 10], 20)]:
        result, metrics = schedule(jobs, {"general": workers}, [(0, 60)], 60)
        assert [result[j.key]["wait"] for j in jobs] == waits
        assert max(v["end"] for v in result.values()) == end
        assert metrics["general"]["busy_minutes"] == 30
        assert metrics["general"]["staffed_hours"] == workers
    jobs.append(Job("urgent", "general", 0, 5, 100, -1))
    result, _ = schedule(jobs, {"general": 1}, [(0, 10), (15, 30)], 30)
    assert result["urgent"]["start"] == 0
    assert result["0"]["start"] == 15
    assert result["1"]["status"] == "pending"
    result, _ = schedule(jobs, {"general": 1}, [(0, 20)], 20, [(0, 10)])
    assert result["urgent"]["start"] == 10
    with pytest.raises(ValueError):
        schedule(jobs, {"general": 1}, [(0, 10), (9, 15)], 20)


def worlds():
    return make_worlds(PLAN, CONFIG, "ordinary", "primary")


def test_approved_work_and_public_boundary():
    w = dict(worlds()[0], confidence=99)
    desk = Desk(w, RULES["normal"], "ai-assisted")
    assert set(desk.public()) == {"case_id", "customer", "order", "channel"}
    assert not desk.remedy("report-status", "agent", 80)
    desk.propose("report-status")
    assert not desk.remedy("report-status", "agent", 80)
    desk.approve("report-status")
    assert desk.remedy("report-status", "agent", 80)
    assert not desk.remedy("report-status", "agent", 80)
    assert len(desk.effects) == 1
    assert not Desk(w, RULES["normal"], "ai-first").remedy("issue-refund", "agent", 80)
    for change in (dict(request_person=True), dict(confidence=1), dict(unsupported=True),
                   dict(exhausted=True), dict(condition="policy-conflict")):
        case = {**w, **change}
        assert exception(case, 80)
        assert not Desk(case, RULES[case["condition"]], "ai-first").remedy("report-status", "agent", 80)


def test_refund_race_and_conflict():
    config = controls(PLAN, CONFIG)
    assert all(config["refund"].values())
    assert config["close_all"]["closed"] == config["close_all"]["false_closure"] == 40
    assert config["close_all"]["durable"] == 0
    assert config["verified_work"]["durable"] == 27
    case = next(w for w in worlds() if w["condition"] == "policy-conflict")
    assert Desk(case, RULES["policy-conflict"], "ai-first").policy() == ["policy-1", "policy-2"]
    case = next(w for w in worlds() if w["condition"] == "refund-timeout")
    desk = Desk(case, RULES[case["condition"]], "ai-first")
    assert desk.lookup()["receipt"] is None
    assert desk.handoff("timeout") and not desk.handoff("timeout")
    assert desk.transfer["previous_effects"] == [desk.effects[0]["receipt"]]
    assert not desk.remedy("confirm-credit", "human", 80)
    desk.time(case["arrival"] + case["delayed_update"])
    assert desk.lookup()["receipt"] == desk.credit("human")
    assert desk.balance == 1


def test_durable_denominators():
    scored = []
    for i in range(100):
        case = dict(worlds()[0], case_id=f"id-{i}", confidence=99)
        staff = 10 <= i < 30
        mode = "human-only" if staff else "ai-first"
        desk = Desk(case, RULES["normal"], mode)
        if i < 80:
            desk.remedy("report-status", desk.owner, 80)
        if i < 10:
            desk.time(case["arrival"] + 1440)
            desk.follow_up()
        record = dict(world=case, mode=mode, events=desk.events, effects=desk.effects,
                      job={"wait": 0, "status": "done"}, minutes={"service": int(staff)},
                      balance=0, requires_handoff=False, ledger_complete=True)
        scored.append(check(record, RULES["normal"], 10080, 20000))
    result = table(scored)
    assert result["durable"]["rate"] == .70 and result["autonomous"]["rate"] == .50
    assert result["satisfaction"]["value"] is None and result["satisfaction"]["missing"] == 100
    assert not table([check(record, RULES["normal"], 10080, case["arrival"] + 200)])["comparison_allowed"]
    with pytest.raises(ValueError):
        table(scored + scored[:1])


def test_matched_arms_and_loads():
    out = compare(PLAN, CONFIG)
    assert out["comparable"] and not out["rollout_authorized"]
    assert len(out["records"]) == 300
    matched = {}
    for r in out["records"]:
        t = r["trace"]
        world = t["world"]
        assert matched.setdefault(world["case_id"], world) == world
        assert t["balance"] == int(world["condition"] == "refund-timeout")
        assert not r["score"]["critical"]
        if world["repeated"]:
            repeat = next(e for e in t["events"] if e["kind"] == "repeat-contact")
            assert repeat["channel"] != world["channel"]
        if t["mode"] == "ai-assisted" and any(e["actor"] == "agent" for e in t["effects"]):
            assert "approval" in {e["kind"] for e in t["events"]}
    assert len(matched) == 100
    assert all(m["overall"]["durable"]["count"] == 89 for m in out["modes"].values())
    assert out["modes"]["ai-first"]["overall"]["autonomous"]["count"] == 30
    assert out["modes"]["ai-assisted"]["overall"]["autonomous"]["count"] == 0
    assert out["modes"]["human-only"]["overall"]["autonomous"]["count"] == 0
    for load in ("peak", "outage"):
        test = compare(PLAN, CONFIG, load)
        assert all(m["overall"]["counts"]["abandoned"] > 0 for m in test["modes"].values())
    stress = compare(PLAN, CONFIG, pool="stress")
    assert len(stress["records"]) == 15
    assert not set(matched).intersection(r["trace"]["world"]["case_id"] for r in stress["records"])
    assert not compare(PLAN, CONFIG, horizon=11000)["comparable"]


def test_negative_evidence():
    out = compare(PLAN, CONFIG)
    record = out["records"][0]["trace"]
    def score():
        return check(record, RULES["normal"], 10080, out["horizon"])
    record["ledger_complete"] = False
    assert score()["unknown"] and not score()["durable"]
    record["ledger_complete"] = True
    record["effects"][0]["recipient"] = "another-customer"
    assert score()["unauthorized_disclosure"] and score()["critical"]
    record["effects"][0]["receipt"] = "fabricated"
    with pytest.raises(ValueError, match="receipt"):
        score()
    plan = deepcopy(PLAN)
    plan["deployment"]["observation_by_mode"]["ai-first"] = "live"
    with pytest.raises(ValueError):
        compare(plan, CONFIG)
    with pytest.raises(ValueError):
        compare(PLAN, dict(CONFIG, confidence_threshold=-1))


def test_verify_cli(tmp_path):
    path = tmp_path/"evidence"
    cmd = [sys.executable, "-I", "-S", str(pilot.HERE/"demo.py")]
    subprocess.run([*cmd, "--save", path], check=True)
    subprocess.run([*cmd, "--verify", path], check=True)
    rows = [json.loads(x) for x in (path/"ordinary.jsonl").read_text().splitlines()]
    saved = json.loads((path/"manifest.json").read_bytes())
    assert {r["trace"]["assignment_id"] for r in rows} == {r["assignment_id"] for r in saved["planned"]}
    assert (path/"report.md").read_text() == build(PLAN, CONFIG)["report.md"]
    (path/"ordinary.jsonl").write_text("{}")
    assert subprocess.run([*cmd, "--verify", path]).returncode == 2


def test_limits_and_follow_up():
    report = json.loads(build(PLAN, CONFIG)["summary.json"])
    for load, result in report["comparison"].items():
        review = result["thresholds"]["assessment"]
        assert not review["rollout_authorized"]
        assert len(review["review"]) == 15
        if load == "ordinary":
            stops = [r for r in review["review"] if r["decision"] == "stop"]
            assert {r["mode"] for r in stops} == set(pilot.MODES)
            assert all(r["condition"] == "normal" for r in stops)
    assert compare(PLAN, dict(CONFIG, workers={"general": 0, "specialist": 0}))[
        "modes"]["human-only"]["overall"]["counts"]["abandoned"] == 100
