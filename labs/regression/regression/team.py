"""Exhaustively replay two refund workers under a bounded message schedule.

The dispatcher gives each worker the same request. Published receipts are
visible to both workers. The atomic refund ledger is private to the service.
"""
from copy import deepcopy
from hashlib import sha256
from itertools import combinations
import re

from winnilab import bundle
from winnilab.cli import _difference
from winnilab.engine import Scheduler


def _stages(case):
    if type(case) is not dict or case.keys() != {"id", "amount_cents", "fault"}:
        raise ValueError("Expected id, amount_cents and fault")
    if type(case["id"]) is not str or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", case["id"]):
        raise ValueError("Invalid request id. Use 1–64 ASCII letters, digits, underscores or hyphens")
    if type(case["amount_cents"]) is not int or not 1 <= case["amount_cents"] <= 1_000_000:
        raise ValueError("amount_cents must be an integer from 1 to 1000000")
    if type(case["fault"]) is not str or case["fault"] not in ("lost_reply", "none"):
        raise ValueError("Expected lost_reply or none")
    support = ["deliver", "decide", "send", "publish"]
    billing = support.copy()
    if case["fault"] == "lost_reply":
        support.insert(3, "retry")
    return {"S": support, "B": billing}


def schedules(case):
    """Enumerate every interleaving that preserves both workers' local order."""
    stages = _stages(case)
    slots = range(len(stages["S"]) + len(stages["B"]))
    return ("".join("S" if i in support else "B" for i in slots)
            for support in combinations(slots, len(stages["S"])))


def _dispatch(case, schedule):
    stages = _stages(case)
    slots = sum(map(len, stages.values()))
    if (type(schedule) is not str or len(schedule) != slots or
            any(schedule.count(k) != len(v) for k, v in stages.items())):
        raise ValueError(f"Schedule must contain {len(stages['S'])} S and 4 B turns")
    clock = Scheduler()
    prior = {}
    for step, worker in enumerate(schedule, 1):
        stage = stages[worker].pop(0)
        clock.schedule(step, (worker, stage, prior.get(worker, []), {}, int(stage == "retry")))
        prior[worker] = [step]
    state = dict(inboxes={k: case.copy() for k in stages}, agents={}, shared=None, ledger=[])
    handoff = dict(id="handoff", state=state, event=clock.executed + 1, clock_ms=clock.now,
                   next_seq=clock.next_seq, queue=clock.snapshot())
    return clock, handoff


def _refund(ledger, key, agent, amount, step):
    """Deduplicate atomically for this run, even when a reply is lost."""
    for row in ledger:
        if row["key"] == key:
            return "reused", row["receipt"]
    receipt = f"R-{len(ledger) + 1}"
    ledger.append(dict(agent=agent, key=key, receipt=receipt, amount_cents=amount, step=step))
    return "credited", receipt


def _turn(state, agent, stage, policy, step):
    if stage == "deliver":
        request = state["inboxes"].pop(agent)
        state["agents"][agent] = dict(request=request, key=None, receipt=None)
        return "delivered"
    worker = state["agents"][agent]
    request = worker["request"]
    if stage == "decide":
        if state["shared"] is not None:
            worker["receipt"] = state["shared"]
            return "skip"
        worker["key"] = request["id"] if policy == "shared" else f"{request['id']}:{agent}"
        return "issue"
    # Keep no-op turns so comparisons never move another worker's messages.
    if worker["key"] is None:
        return "skipped"
    if stage == "publish":
        state["shared"] = worker["receipt"]
        return "published"
    action, receipt = _refund(state["ledger"], worker["key"], agent, request["amount_cents"], step)
    lost = agent == "S" and stage == "send" and request["fault"] == "lost_reply"
    worker["receipt"] = None if lost else receipt
    return action


def _judge(ledger, workers, amount):
    results = {}
    for agent, worker in workers.items():
        credits = sum(r["agent"] == agent for r in ledger)
        receipt = worker["receipt"]
        valid = any(r["receipt"] == receipt and r["amount_cents"] == amount for r in ledger)
        verdict = "pass" if valid and credits <= 1 else "fail"
        results[agent] = dict(credits=credits, receipt=receipt, verdict=verdict)
    passed = (len(ledger) == 1 and ledger[0]["amount_cents"] == amount and
              all(r["verdict"] == "pass" and r["receipt"] == ledger[0]["receipt"]
                  for r in results.values()))
    return results, "pass" if passed else "fail"


def _execute(case, schedule, policy, clock, handoff):
    if type(policy) is not str or policy not in ("local", "shared"):
        raise ValueError("Expected local or shared policy")
    state = deepcopy(handoff["state"])
    events = []
    first_issue = conflict = None
    for _, (agent, stage, _, _, _) in clock:
        step = clock.executed
        action = _turn(state, agent, stage, policy, step)
        worker = state["agents"][agent]
        event = dict(step=step, agent=agent, stage=stage, action=action,
                     key=worker["key"], receipt=worker["receipt"], shared=state["shared"])
        events.append(event)
        if action == "issue":
            if first_issue is None:
                first_issue = event
            elif first_issue["key"] != event["key"]:
                conflict = [first_issue["step"], step]
    agents, verdict = _judge(state["ledger"], state["agents"], case["amount_cents"])
    report = dict(case=case.copy(), schedule=schedule, policy=policy, handoff=handoff,
                  events=events, ledger=state["ledger"], agents=agents,
                  verdict=verdict, conflict=conflict)
    report["digest"] = sha256(bundle.canonical(report)).hexdigest()
    return report


def run(case, schedule, policy="local"):
    """Fan out one request and run the two workers locally."""
    clock, handoff = _dispatch(case, schedule)
    return _execute(case, schedule, policy, clock, handoff)


def verify(report):
    """Recompute all evidence, including the pending turns and the digest."""
    if type(report) is not dict or not {"case", "schedule", "policy"} <= report.keys():
        raise ValueError("Expected a saved team report")
    if len(bundle.canonical(report)) > bundle.MAX_BYTES:
        raise ValueError("Report exceeds 16 MiB")
    expected = run(report["case"], report["schedule"], report["policy"])
    difference = _difference(expected, report, "report")
    if difference:
        raise ValueError(f"Replay mismatch at {difference}")
    return expected


def fork(report, policy="shared"):
    """Restore both inboxes, the service and every queued turn at handoff."""
    verify(report)
    handoff = deepcopy(report["handoff"])
    clock = Scheduler.restore(handoff)
    return _execute(report["case"], report["schedule"], policy, clock, handoff)
