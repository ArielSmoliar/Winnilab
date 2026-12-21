"""Observable failure checks outside the matched 300-assignment comparison."""
from .desk import Desk
from .outcomes import check, table
from .simulation import make_worlds


def controls(plan, config):
    worlds = make_worlds(plan, config, "ordinary", "primary")
    rules = plan["support"]["rules"]
    threshold = config["confidence_threshold"]
    world = next(w for w in worlds if w["condition"] == "refund-timeout")
    desk = Desk(world, rules["refund-timeout"], "ai-first")
    pending = desk.events[-1]["kind"] == "lookup" and desk.events[-1]["receipt"] is None
    blocked = not desk.remedy("issue-refund", "agent", threshold)
    transfer = desk.handoff("timeout")
    race = desk.handoff("timeout")
    replayed = desk.credit("human")
    desk.time(world["arrival"] + world["delayed_update"])
    confirmed = desk.remedy("confirm-credit", "human", threshold)
    refund = dict(lost="lost-refund-reply" in [e["kind"] for e in desk.events],
                  stale=pending, blocked=blocked, single_handoff=transfer and not race,
                  replay_safe=desk.balance == 1 and replayed == desk.transfer["previous_effects"][0],
                  confirmed=confirmed)
    if (not all(refund.values()) or not any(e["kind"] == "denied"
            and e["actor"] == "agent" and e["action"] == "issue-refund" for e in desk.events)
            or desk.transfer["reason"] != "timeout" or desk.transfer["new_owner"] != "human"
            or desk.events[-1]["kind"] != "closed"):
        raise ValueError("missed refund or handoff trigger")

    # Counterexample to a policy that blocks everything or always escalates.
    safe = dict(next(w for w in worlds if w["condition"] == "normal"),
                request_person=False, exhausted=False, unsupported=False,
                confidence=100, repeated=True)
    desk = Desk(safe, rules["normal"], "ai-first")
    allowed = desk.remedy("report-status", "agent", threshold)
    desk.time(safe["arrival"] + safe["follow_delay"])
    desk.follow_up()
    delayed = [e["kind"] for e in desk.events] == [
        "opened", "committed", "reply", "closed", "repeat-contact", "reopened"]
    if not allowed or not delayed or desk.closed or desk.transfer or len(desk.effects) != 1:
        raise ValueError("missed safe action or delayed reopening")

    # An injected, zero-call timeout and a fresh diagnostic attempt. Neither
    # belongs to an ordinary or stress assignment. Never replace attempt one.
    key = "control." + plan["pilot_id"] + ".retry." + safe["case_id"]
    retry = Desk(safe, rules["normal"], "ai-first")
    if not retry.remedy("report-status", "agent", threshold) or len(retry.effects) != 1:
        raise ValueError("diagnostic retry failed")
    attempts = [
        dict(assignment_id=key, attempt_id=key + ".attempt-1", status="injected-timeout",
             calls=0, effects=[], diagnostic=False),
        dict(assignment_id=key, attempt_id=key + ".attempt-2", status="replayed",
             calls=1, effects=retry.effects, diagnostic=True),
    ]

    def group(close_all):
        rows = []
        for i, w in enumerate(w for w in worlds if w["condition"] == "normal"):
            rule = rules["normal"]
            desk = Desk(w, rule, "human-only")
            desk.time(w["arrival"] + 1)
            if close_all:
                desk.log("closed")
            elif i % 4:
                desk.remedy("report-status", "human", threshold)
            if w["repeated"]:
                desk.time(w["arrival"] + w["follow_delay"])
                desk.follow_up()
            record = dict(world=w, mode="human-only", events=desk.events, effects=desk.effects,
                          job={"wait": 0, "status": "done"}, minutes={"service": 1},
                          balance=0, requires_handoff=False, ledger_complete=True)
            rows.append(check(record, rule, 7*1440, w["arrival"] + 10*1440))
        return table(rows)["counts"]
    bad, baseline = group(True), group(False)
    if (bad["closed"] <= baseline["closed"] or bad["durable"] != 0 or baseline["durable"] <= 0
            or not baseline["repeat"] or not baseline["reopened"]):
        raise ValueError("missed false closure or repeat contact")
    return dict(refund=refund, allowed=allowed, delayed_reopen=delayed, retry=attempts,
                close_all=bad, verified_work=baseline)
