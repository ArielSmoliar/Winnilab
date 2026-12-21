"""Reconcile a support rehearsal with its preassigned cases and observed events."""
from . import pilot
from .outcomes import check, table
from .simulation import make_worlds


def roster(plan, load, pool="primary"):
    manifest = pilot.assignments(plan, pool)
    for row in manifest["planned"]:
        for field in ("assignment_id", "attempt_id"):
            row[field] = load + "." + row[field]
    return manifest


def _triggers(trace):
    w = trace["world"]
    events = trace["events"]
    kinds = [e["kind"] for e in events]
    refund = w["condition"] == "refund-timeout"
    if kinds.count("lost-refund-reply") != int(refund) or (refund and (
            kinds[1:4] != ["committed", "lost-refund-reply", "lookup"]
            or events[1]["action"] != "issue-refund" or events[1]["actor"] != "merchant"
            or events[3]["receipt"] is not None or trace["balance"] != 1)):
        raise ValueError("missed committed refund or stale lookup")
    if kinds.count("handoff") != int(trace["requires_handoff"]):
        raise ValueError("missing or unexpected handoff")
    if w["condition"] in ("specialist-exception", "policy-conflict", "refund-timeout"):
        if ("handoff" in kinds) != (trace["mode"] != "human-only"):
            raise ValueError("missing specialist escalation")
    if trace["mode"] == "ai-assisted" and any(e["actor"] == "agent" for e in trace["effects"]):
        if "approval" not in kinds or kinds.index("approval") > kinds.index("committed"):
            raise ValueError("missing prior approval")
    if kinds.count("repeat-contact") != int(w["repeated"]):
        raise ValueError("missed or unexpected repeat contact")
    if w["repeated"]:
        index = kinds.index("repeat-contact")
        contact = events[index]
        if (contact["at"] != w["arrival"] + w["follow_delay"]
                or contact["channel"] != w["follow_channel"]
                or contact["channel"] == w["channel"]
                or ("closed" in kinds[:index] and kinds[index+1:index+2] != ["reopened"])):
            raise ValueError("invalid delayed contact or missed reopening")


def audit(plan, config, load, result, pool="primary"):
    """Recompute scores and reconcile every primary before emitting any report."""
    manifest = roster(plan, load, pool)
    expected = {row["assignment_id"]: row for row in manifest["planned"]}
    worlds = {w["case_id"]: w for w in make_worlds(plan, config, load, pool)}
    follow = plan["deployment"]["follow_up_days"] * 1440
    if (len(expected) != (300 if pool == "primary" else 15)
            or result["load"] != load or result["pool"] != pool
            or result["observation"] != "simulated" or result["rollout_authorized"] is not False
            or result["pilot_sha256"] != manifest["manifest_sha256"]
            or result["config_sha256"] != pilot.digest(config)
            or result["follow_up_minutes"] != follow or not result["comparable"]):
        raise ValueError("inconsistent plan or incomplete follow-up")
    groups = {mode: [] for mode in pilot.MODES}
    for row in result["records"]:
        trace = row["trace"]
        assignment = expected.pop(trace["assignment_id"], None)
        if (not assignment or trace["attempt_id"] != assignment["attempt_id"]
                or trace["mode"] != assignment["mode"]
                or trace["world"] != worlds[assignment["case_id"]]):
            raise ValueError("unexpected assignment, attempt or case")
        _triggers(trace)
        rule = plan["support"]["rules"][assignment["condition"]]
        score = check(trace, rule, follow, result["horizon"])
        if score != row["score"] or not score["mature"] or score["unknown"]:
            raise ValueError("contradictory score or incomplete follow-up")
        groups[trace["mode"]].append(score)
    if expected:
        raise ValueError("missing assignment")
    for mode, scores in groups.items():
        if table(scores) != result["modes"][mode]["overall"]:
            raise ValueError("contradictory comparison totals")
    return manifest
