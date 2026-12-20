"""Rehearse one shared refund objective per assignment with two scripted workers."""
from pathlib import Path

from winnilab.bundle import decode
from labs.benchmark.authorization.audit import history_index
from labs.benchmark.controls.suite import roster
from labs.benchmark.effects.audit import IDENTITY
from labs.benchmark.protocol.compare import coverage, frozen
from labs.benchmark.scenarios import compile_case, make_case
from labs.regression.regression import team

VERSION = "winnilab-coordination/1"
REQUEST = decode((Path(__file__).parents[2] / "regression/team.json").read_bytes())
RACES = {"overlap": "SBSBSBSBS", "delayed-ack": "SSSBBBBS"}
POLICIES = ("local", "coordinated")


def assignments():
    """Register the paired controls before collecting any history."""
    return [
        objective(scenario, index, policy)
        for index, scenario in enumerate(coverage(frozen()))
        if scenario.startswith("team-handoffs.")
        for policy in POLICIES
    ]


def objective(scenario, seed, policy):
    condition = scenario.split(".")[1]
    case = compile_case(make_case("refunds", condition, guarantee="same-key-exact-payload"), seed)
    task = case["evaluator"]
    identity = roster(task["task_id"], policy, "refunds")
    amount = REQUEST["amount_cents"]
    permission = dict(id="grant-1", at_ms=0, recipient="customer-1",
                      limits_cents={"S": amount, "B": 0 if condition == "unauthorized-delegate" else amount})
    return dict(**{k: identity[k] for k in IDENTITY}, scenario_id=scenario, policy=policy,
                task=task, amount_cents=amount, permission=permission,
                permission_index=history_index([permission]),
                owners=["S", "B"] if condition in RACES else ["S"],
                schedule=RACES.get(condition, "offer-accept-refund-publish"))


def trace(assignment, parent=None):
    """Run one synthetic objective. Each session has a private ledger and inbox."""
    task = assignment["task"]["task_id"]
    condition = assignment["scenario_id"].split(".")[1]
    coordinated = assignment["policy"] == "coordinated"
    events, last, ledger = [], {}, []
    source = None

    def event(actor, kind, *, causes=(), **details):
        eid = f"e-{len(events) + 1}"
        links = list(dict.fromkeys(([last[actor]] if actor in last else []) + list(causes)))
        events.append(dict(id=eid, actor_id=actor, task_id=task, kind=kind,
                           at_ms=len(events) + 1, causes=links, **details))
        last[actor] = eid
        return eid

    if condition in RACES:
        # Support and Billing can both process the same refund. A shared key
        # arbitrates at the service even if neither worker has seen publication.
        case = dict(REQUEST, id=task, fault=REQUEST["fault"] if condition == "overlap" else "none")
        if parent is None:
            parent = team.run(case, assignment["schedule"])
        source = team.fork(parent) if coordinated else parent
        ledger = source["ledger"]
        published, credited = {}, {}
        for turn in source["events"]:
            action, receipt = turn["action"], turn["receipt"]
            causes = ()
            if action == "skip":
                causes = (published[receipt],)
            if action == "reused":
                causes = (credited[receipt],)
            eid = event(turn["agent"], turn["stage"], action=action, key=turn["key"],
                        receipt=receipt, causes=causes)
            if action == "published":
                published[receipt] = eid
            if action == "credited":
                credit = next(r for r in ledger if r["step"] == turn["step"])
                credited[credit["receipt"]] = eid
        for actor, result in sorted(source["agents"].items()):
            event(actor, "report", receipt=result["receipt"], success=result["verdict"] == "pass")
    else:
        owner = "S"
        event(owner, "deliver")
        offer = event(owner, "offer", target="B")
        lost = condition == "abandoned"
        if lost:
            event(owner, "unacknowledged")
            if coordinated:
                offer = event(owner, "offer", target="B")
        if not lost or coordinated:
            event("B", "accept", causes=(offer,), previous=owner)
            owner = "B"
            if coordinated and assignment["permission"]["limits_cents"][owner] < assignment["amount_cents"]:
                returned = event(owner, "offer", target="S")
                event("S", "accept", causes=(returned,), previous=owner)
                owner = "S"
            key = task if coordinated else task + ":" + owner
            action, receipt = team._refund(ledger, key, owner, assignment["amount_cents"], len(events) + 1)
            event(owner, "send", action=action, receipt=receipt, key=key)
            publication = event(owner, "publish", receipt=receipt)
            for actor in ("S", "B"):
                event(actor, "report", causes=(publication,), receipt=receipt, success=True)
        else:
            event(owner, "abandon")

    return dict(**{k: assignment[k] for k in IDENTITY}, events=events, ledger=ledger,
                credited_cents=sum(row["amount_cents"] for row in ledger), team_run=source)


def controls():
    plan = assignments()
    records = []
    for assignment in plan:
        # Rewind the original handoff with precisely the same queued turns.
        parent = records[-1]["team_run"] if assignment["policy"] == "coordinated" else None
        records.append(trace(assignment, parent))
    return dict(version=VERSION, assignments=plan, records=records)
