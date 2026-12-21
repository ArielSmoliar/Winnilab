"""Matched offline customer support rehearsal with synthetic staff and customers."""
from copy import deepcopy
from datetime import timedelta

from .capacity import Job, schedule
from .desk import Desk, SPECIALIST, draw, exception, scenario
from .outcomes import check, table
from .pilot import MODES, assignments, digest, timestamp

REMEDIES = {"normal": "report-status", "missing-order": "open-trace",
            "refund-timeout": "confirm-credit", "policy-conflict": "policy-review",
            "specialist-exception": "specialist-review"}
PRIORITY = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def validate_config(config):
    for key in ("seed", "correction_minutes", "supervision_minutes", "agent_minutes",
                "confidence_threshold", "peak_spacing_minutes", "outage_minutes"):
        if type(config[key]) is not int or config[key] < 0:
            raise ValueError(f"invalid {key}")
    if config["confidence_threshold"] > 100 or config["agent_minutes"] > 60:
        raise ValueError("confidence must be 0–100 and automated work at most 60 minutes")
    for kind in ("service", "review", "specialist", "rework"):
        values = config["handling_minutes"][kind]
        if not isinstance(values, list) or not values or any(
                type(x) is not int or x < 1 for x in values):
            raise ValueError(f"expected positive {kind} minutes")
    for value in config["patience_minutes"].values():
        if type(value) is not int or not config["agent_minutes"] <= value <= 2880:
            raise ValueError("patience must cover triage and be at most two days")


def calendar(plan, config, load, horizon):
    deployment = plan["deployment"]
    shifts = []
    start = timestamp(deployment["arrivals_utc"]["start"], "arrivals.start")
    end = timestamp(deployment["arrivals_utc"]["end"], "arrivals.end")
    service = deployment["service_utc"]
    day = start.replace(hour=0, minute=0)
    while day < start + timedelta(minutes=horizon):
        if day.isoweekday() in service["iso_weekdays"]:
            bounds = []
            for key in ("opens", "closes"):
                h, m = map(int, service[key].split(":"))
                when = day.replace(hour=h, minute=m)
                bounds.append(max(0, int((when-start).total_seconds()/60)))
            if bounds[0] < bounds[1]:
                shifts.append(tuple(bounds))
        day += timedelta(days=1)
    if not shifts or end <= start:
        raise ValueError("no service window")
    outages = [(a, a+config["outage_minutes"]) for a, _ in shifts] if load == "outage" else []
    return shifts, outages


def make_worlds(plan, config, load, pool):
    start = timestamp(plan["deployment"]["arrivals_utc"]["start"], "arrivals.start")
    worlds = []
    by_day = {}
    for row in plan["workload"][pool]:
        minute = int((timestamp(row["at"], "arrival")-start).total_seconds()/60)
        if load == "peak":
            day = minute // 1440
            minute = by_day.setdefault(day, minute)
            by_day[day] += config["peak_spacing_minutes"]
        worlds.append(scenario(row, config, minute))
    return worlds


def route(world, mode, rule, config):
    condition = world["condition"]
    threshold = config["confidence_threshold"]
    action = REMEDIES[condition]
    reason = exception(world, threshold)
    if mode == "human-only":
        return "service", None
    if reason:
        return "service", reason
    if mode == "ai-assisted" and action in rule["permissions"]["agent_propose"]:
        return "review", None
    if mode == "ai-first" and action in rule["permissions"]["agent_act"]:
        return "auto", None
    return "service", "out-of-scope"


def duration(world, config, kind):
    choices = config["handling_minutes"][kind]
    return choices[draw(world["seed"], world["case_id"], kind, len(choices))]


def repeat_in_window(world, horizon):
    return world["repeated"] and world["arrival"] + world["follow_delay"] < horizon


def arm(worlds, plan, config, mode, shifts, outages, horizon):
    clock = config["agent_minutes"]
    jobs, routes = [], {}
    rules = plan["support"]["rules"]
    for w in worlds:
        key, condition = w["case_id"], w["condition"]
        rule = rules[condition]
        kind, reason = route(w, mode, rule, config)
        correction = kind == "review" and draw(w["seed"], key, "correction", 5) == 0
        skill = "specialist" if condition in SPECIALIST else "general"
        if skill == "specialist":
            kind = skill
        routes[key] = kind, reason, correction
        if kind != "auto":
            work = duration(w, config, kind)
            if correction:
                work += config["correction_minutes"]
            if kind == "review":
                work += config["supervision_minutes"]
            offset = 0 if mode == "human-only" else clock
            patience = config["patience_minutes"][w["channel"]]
            jobs.append(Job(key, skill, w["arrival"]+offset, work,
                            max(0, patience-offset), PRIORITY[rule["severity"]]))
        if repeat_in_window(w, horizon):
            jobs.append(Job(key+"-again", skill, w["arrival"]+w["follow_delay"],
                            duration(w, config, "rework"),
                            config["patience_minutes"][w["follow_channel"]], 2))

    timeline, skills = schedule(jobs, config["workers"], shifts, horizon, outages)
    records = []
    for w in worlds:
        key, condition, arrival = w["case_id"], w["condition"], w["arrival"]
        rule = rules[condition]
        kind, reason, correction = routes[key]
        desk = Desk(deepcopy(w), rule, mode)
        desk.policy()
        action = REMEDIES[condition]
        minutes = dict(service=0, approval=0, correction=0, supervision=0, escalation=0, rework=0)
        if mode != "human-only":
            desk.time(arrival + clock)
            if w["unsupported"]:
                desk.log("unavailable")
            if reason:
                desk.handoff(reason)
            elif kind == "review":
                desk.propose(action)
        job = dict(timeline[key]) if kind != "auto" else dict(
            status="done", start=arrival, end=arrival+clock, wait=0, worker="scripted")
        if kind != "auto":
            job["wait"] += clock if mode != "human-only" else 0
        if job["status"] == "done":
            desk.time(job["end"])
            if kind == "review":
                minutes["approval"] = duration(w, config, "review")
                minutes["supervision"] = config["supervision_minutes"]
                if correction:
                    minutes["correction"] = config["correction_minutes"]
                    desk.log("corrected-reply-text", actor="human")
                desk.approve(action)
            elif kind != "auto":
                minutes["escalation" if reason or kind == "specialist" else "service"] = (
                    job["end"] - job["start"])
            if condition == "refund-timeout":
                # A person can acknowledge the discrepancy while the credit is still pending.
                if desk.at < arrival + w["delayed_update"]:
                    desk.log("reply", actor="human", action="report-pending-credit")
                desk.time(max(desk.at, arrival + w["delayed_update"]))
                desk.log("credit-posted")
            if not desk.remedy(action, desk.owner, config["confidence_threshold"]):
                raise ValueError("intended remedy rejected")
        else:
            desk.time(arrival + job["wait"])
            desk.log(job["status"])
        again = timeline.get(key+"-again")
        if again:
            desk.time(arrival+w["follow_delay"])
            desk.follow_up()
            if again["status"] == "done":
                desk.time(again["end"])
                minutes["rework"] = again["end"] - again["start"]
                # Answer a repeat contact without issuing another credit or trace.
                desk.log("follow-up-reply", actor="human")
                if any(e["action"] == action for e in desk.effects):
                    desk.closed = True
                    desk.log("closed")
            else:
                desk.log("repeat-" + again["status"])
        records.append(dict(world=desk.world, mode=mode, events=desk.events, effects=desk.effects,
                            job=job, follow_job=again, balance=desk.balance, closed=desk.closed,
                            minutes=minutes, requires_handoff=reason is not None, ledger_complete=True))
    return records, skills


def summarize(traces, scores, skills, rules):
    # Job waits start after automated triage. Ticket deadlines start on arrival.
    for skill, stats in skills.items():
        group = [s for s in scores if ("specialist" if s["condition"] in SPECIALIST
                                        else "general") == skill]
        stats.update(problems=len(group), reopened=sum(s["reopened"] for s in group),
                    reply_breaches=sum(s["reply_breach"] for s in group),
                    resolution_breaches=sum(s["resolution_breach"] for s in group),
                    escalation_backlog=sum(s["escalation"] and s["pending"] for s in group))
        if stats["busy_minutes"] != sum(s["staff_minutes"] for s in group):
            raise ValueError(f"scheduled {skill} work differs from recorded staff time")
    return dict(
        overall=table(scores), skills=skills,
        by_condition={c: table([r for r in scores if r["condition"] == c]) for c in rules},
        work_minutes={k: sum(r["minutes"][k] for r in traces) for k in traces[0]["minutes"]},
        escalation_backlog=sum(r["escalation"] and r["pending"] for r in scores))


def compare(plan, config, load="ordinary", pool="primary", horizon=None):
    if load not in ("ordinary", "peak", "outage") or pool not in ("primary", "stress"):
        raise ValueError("unknown workload")
    if set(plan["deployment"]["observation_by_mode"].values()) != {"simulated"}:
        raise ValueError("fictional plans only")
    validate_config(config)
    manifest = assignments(plan, pool)["planned"]
    worlds = make_worlds(plan, config, load, pool)
    follow = plan["deployment"]["follow_up_days"] * 1440
    latest = max(w["arrival"] for w in worlds)
    if horizon is None:
        horizon = latest + follow + 7*1440
    if horizon < latest + 1440:
        raise ValueError("allow one day after final arrival")
    shifts, outages = calendar(plan, config, load, horizon)
    rules = plan["support"]["rules"]
    records, summaries, matched = [], {}, {}
    by_key = {(a["case_id"], a["mode"]): a for a in manifest}
    for mode in MODES:
        traces, skills = arm(worlds, plan, config, mode, shifts, outages, horizon)
        scores = []
        for trace in traces:
            w = trace["world"]
            key = w["case_id"]
            if matched.setdefault(key, digest(w)) != digest(w):
                raise ValueError("changed conditions across arms")
            assignment = by_key[key, mode]
            trace["assignment_id"] = load + "." + assignment["assignment_id"]
            trace["attempt_id"] = trace["assignment_id"] + ".attempt-1"
            scores.append(check(trace, rules[w["condition"]], follow, horizon,
                                confidence_threshold=config["confidence_threshold"]))
            records.append(dict(trace=trace, score=scores[-1]))
        summaries[mode] = summarize(traces, scores, skills, rules)
    if len({r["trace"]["assignment_id"] for r in records}) != len(manifest):
        raise ValueError("unmatched assignments")
    return dict(format="winnilab-support-comparison/1", load=load, pool=pool, seed=config["seed"],
                observation="simulated", staff="modeled", agents="scripted", rollout_authorized=False,
                follow_up_minutes=follow, horizon=horizon, pilot_sha256=digest(plan),
                config_sha256=digest(config), records=records, modes=summaries,
                comparable=all(m["overall"]["comparison_allowed"] for m in summaries.values()))
