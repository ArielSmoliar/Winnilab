"""Reconcile a support rehearsal with its preassigned cases and observed events."""
from . import pilot
from .outcomes import check, required_reason
from .simulation import arm, calendar, make_worlds, repeat_in_window, summarize


def roster(plan, load, pool="primary"):
    manifest = pilot.assignments(plan, pool)
    for row in manifest["planned"]:
        for field in ("assignment_id", "attempt_id"):
            row[field] = load + "." + row[field]
    return manifest


def _triggers(trace, rule, threshold, horizon):
    w = trace["world"]
    events = trace["events"]
    kinds = [e["kind"] for e in events]
    versions = ["policy-1"] if w["condition"] == "policy-conflict" else []
    versions.append(w["version"])
    if [e.get("versions") for e in events if e["kind"] == "policy-lookup"] != [versions]:
        raise ValueError("missing or contradictory policy lookup")
    refund = w["condition"] == "refund-timeout"
    if kinds.count("lost-refund-reply") != int(refund) or (refund and (
            kinds[1:4] != ["committed", "lost-refund-reply", "lookup"]
            or events[1]["action"] != "issue-refund" or events[1]["actor"] != "merchant"
            or events[3]["receipt"] is not None or trace["balance"] != 1)):
        raise ValueError("missed committed refund or stale lookup")
    mode = trace["mode"]
    reason = required_reason(w, mode, rule, threshold)
    required = reason is not None
    transfers = [e.get("reason") for e in events if e["kind"] == "handoff"]
    if trace["requires_handoff"] is not required or transfers != ([reason] if required else []):
        raise ValueError("missing or unexpected handoff")
    if kinds.count("unavailable") != int(mode != "human-only" and w["unsupported"]):
        raise ValueError("unavailable tool evidence mismatch")
    if mode == "ai-assisted" and any(e["actor"] == "agent" for e in trace["effects"]):
        if not any(k in ("approval", "correction") for k in kinds[:kinds.index("committed")]):
            raise ValueError("missing prior approval")
    repeated = repeat_in_window(w, horizon)
    if kinds.count("repeat-contact") != int(repeated):
        raise ValueError("missed or unexpected repeat contact")
    if repeated:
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
            or result["seed"] != config["seed"] or result["staff"] != "modeled"
            or result["agents"] != "scripted" or set(result["modes"]) != set(pilot.MODES)
            or result["observation"] != "simulated" or result["rollout_authorized"] is not False
            or result["pilot_sha256"] != manifest["manifest_sha256"]
            or result["config_sha256"] != pilot.digest(config)
            or result["follow_up_minutes"] != follow or not result["comparable"]):
        raise ValueError("inconsistent plan or incomplete follow-up")
    groups = {mode: [] for mode in pilot.MODES}
    traces = {}
    for row in result["records"]:
        trace = row["trace"]
        assignment = expected.pop(trace["assignment_id"], None)
        if (not assignment or trace["attempt_id"] != assignment["attempt_id"]
                or trace["mode"] != assignment["mode"]
                or trace["world"] != worlds[assignment["case_id"]]):
            raise ValueError("unexpected assignment, attempt or case")
        rule = plan["support"]["rules"][assignment["condition"]]
        threshold = config["confidence_threshold"]
        _triggers(trace, rule, threshold, result["horizon"])
        traces[trace["mode"], assignment["case_id"]] = trace
        score = check(trace, rule, follow, result["horizon"], confidence_threshold=threshold)
        if score != row["score"] or not score["mature"] or score["unknown"]:
            raise ValueError("contradictory score or incomplete follow-up")
        groups[trace["mode"]].append(score)
    if expected:
        raise ValueError("missing assignment")
    shifts, outages = calendar(plan, config, load, result["horizon"])
    for mode, scores in groups.items():
        # Replay in manifest order so queue ties are independent of record order.
        replay, skills = arm(worlds.values(), plan, config, mode, shifts, outages, result["horizon"])
        for expected_trace in replay:
            trace = traces[mode, expected_trace["world"]["case_id"]]
            for field in ("job", "follow_job", "minutes", "events"):
                if field not in trace or trace[field] != expected_trace[field]:
                    raise ValueError(f"contradictory scheduled work or events: {field}")
        summary = summarize(replay, scores, skills, plan["support"]["rules"])
        if summary != result["modes"][mode]:
            raise ValueError("contradictory comparison totals")
    return manifest
