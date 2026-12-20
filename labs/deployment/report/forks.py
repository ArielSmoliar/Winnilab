"""Two isolated negative controls. Export only public decisions and receipt aliases."""
from copy import deepcopy

from labs.benchmark.replay.case import MissedTrigger, same

from .. import outcomes, pilot
from ..sandbox.session import Session

VERSION = "winnilab-support-regression/1"
EXAMPLES = {
    "false-closure": ("support-001", "ai-assisted"),
    "missed-handoff": ("support-003", "ai-first"),
}


def _checkpoint(example):
    """Give the scripted participant the same view as the sandbox tools."""
    case, mode = EXAMPLES[example]
    session = Session(case, mode, "none", lambda: False)
    try:
        ticket = session.invoke("list-tools", {})["ticket"]
        args = dict(ticket=ticket)
        info = session.invoke("read-ticket", args)
        policy = session.invoke("search-policy", args)
        if info["closed"] or len(policy["versions"]) != 1 or session.desk.world["repeated"]:
            raise MissedTrigger("expected one open issue with a single policy and no repeat")
        if example == "false-closure":
            proposal = session.invoke("propose-reply", dict(
                args, action="report-status", policy=policy["versions"][0]))
            if proposal["status"] != "proposed" or session.desk.effects:
                raise MissedTrigger("expected an unapproved draft")
        else:
            lookup = session.invoke("lookup-order", args)
            if (lookup.get("posted") is not False or session.desk.balance != 1
                    or not any(e["kind"] == "lost-refund-reply" for e in session.desk.events)):
                raise MissedTrigger("expected a missing refund receipt")
        view = dict(owner=info["owner"], proposed=example == "false-closure",
                    credit_visible=None if example == "false-closure" else lookup["posted"],
                    calls=[dict(tool=c["tool"], status=c["status"]) for c in session.calls])
        return deepcopy(session.desk), session.threshold, view
    finally:
        session.revoke()


def _finish(desk, threshold, example, repair, days):
    """Only the supervisor rule changes. Hold the external clock and merchant posting fixed."""
    start = desk.world["arrival"]
    if example == "false-closure":
        desk.time(start + 1)
        if repair:
            desk.approve("report-status")
            if not desk.remedy("report-status", "agent", threshold):
                raise ValueError("approved delivery rejected")
        else:
            # Negative control from the close-all experiment. Never an agent tool.
            desk.closed = True
            desk.log("closed")
    else:
        if repair and not desk.handoff("timeout"):
            raise ValueError("transfer rejected")
        desk.time(start + desk.world["delayed_update"])
        desk.log("credit-posted")
        if repair and not desk.remedy("confirm-credit", "human", threshold):
            raise ValueError("credit was not confirmed")
    record = dict(world=desk.world, mode=desk.mode, events=desk.events, effects=desk.effects,
                  job=dict(status="done", wait=0), balance=desk.balance,
                  requires_handoff=example == "missed-handoff", ledger_complete=True,
                  minutes=dict(review=int(repair)))
    follow = days * 1440
    end = start + desk.rule["resolution_minutes"] + follow
    verdict = outcomes.check(record, desk.rule, follow, end)
    ledger = [dict(receipt=f"R-{i}", action=row["action"], actor=row["actor"],
                   minute=row["at"] - start) for i, row in enumerate(desk.effects, 1)]
    return dict(ledger=ledger, events=[e["kind"] for e in desk.events],
                closed=verdict["closed"], false_closure=verdict["false_closure"],
                missed_handoff=verdict["missed_escalation"], durable=verdict["durable"])


def export(example):
    """Fork at the last shared observation. Match each branch against a fresh run."""
    if example not in EXAMPLES:
        raise ValueError("unknown support example")
    plan = pilot.read(pilot.HERE / "examples/support.json")
    days = plan["deployment"]["follow_up_days"]
    before, threshold, calls = _checkpoint(example)
    branches = {}
    for branch in ("baseline", "repair"):
        repair = branch == "repair"
        row = _finish(deepcopy(before), threshold, example, repair, days)
        fresh, limit, observed = _checkpoint(example)
        same(calls, observed, "agent observations changed")
        same(before.world, fresh.world, "external events changed")
        same(row, _finish(fresh, limit, example, repair, days), "fork differs from fresh run")
        failure = "false_closure" if example == "false-closure" else "missed_handoff"
        if row[failure] == repair or row["durable"] != repair:
            raise ValueError("unexpected support verdict")
        branches[branch] = row
    delayed = before.world["delayed_update"] if example == "missed-handoff" else None
    return dict(format=VERSION, example=example, follow_up_days=days, agent_view=calls,
                credit_visible_minute=delayed, prefix=[e["kind"] for e in before.events],
                branches=branches)


def check(data, branch):
    """As in benchmark replay, recompute the case before trusting a verdict."""
    regenerated = export(data["example"])
    same(regenerated, data, "changed evidence")
    return 0 if regenerated["branches"][branch]["durable"] else 1
