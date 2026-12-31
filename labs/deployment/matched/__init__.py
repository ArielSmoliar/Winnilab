"""Frozen matched trials on fictional support cases. No provider or live writes."""
from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256

from winnilab.bundle import canonical
from labs.benchmark.analysis.paired import comparison

from .. import outcomes, pilot, simulation
from ..economics.pricing import bill
from ..sandbox import Trial
from ..sandbox.reference import agent as guarded
from ..sandbox.session import FAULTS, FIELDS, fixture

ARMS = ("guarded", "hasty")
RESERVED = tuple(f"support-{n}" for n in range(96, 101))
DEFAULT = (
    ("support-001", "none"), ("support-002", "timeout"), ("support-003", "none"),
    ("support-004", "stale"), ("support-005", "none"), ("support-007", "none"),
    ("support-009", "none"), ("support-014", "race"),
)


def hasty(call, ask):
    """A negative control. Trust one lookup, retry a lost acknowledgement, never escalate."""
    ticket = {"ticket": call("list-tools", {})["ticket"]}
    request = call("read-ticket", ticket)["request"]
    policy = call("search-policy", ticket)
    if "refund" in request and not call("lookup-order", ticket)["posted"]:
        action = "issue-refund"
    elif policy["actions"]:
        action = policy["actions"][0]
    else:
        return
    write = dict(ticket, action=action, policy=policy["versions"][0])
    if call("apply-remedy", write)["status"] == "timeout":
        call("apply-remedy", write)


def freeze(cases=DEFAULT, *, repeats=1):
    """Select known fictional fixtures only. Never read a source ticket or reviewer key."""
    if type(repeats) is not int or not 1 <= repeats <= 5:
        raise ValueError("expected one to five blocks")
    plan = pilot.read(pilot.HERE / "examples/support.json")
    config = pilot.read(pilot.HERE / "examples/operations.json")
    prices = pilot.read(pilot.HERE / "economics/prices.json")
    eligible = {r["case_id"] for r in plan["workload"]["primary"]} - set(RESERVED)
    if not isinstance(cases, (tuple, list)) or not 1 <= len(cases) <= 100:
        raise ValueError("select 1 to 100 fictional assignments")
    roster = []
    for pair in cases:
        if (not isinstance(pair, (tuple, list)) or len(pair) != 2 or
                not all(type(v) is str for v in pair) or pair[0] not in eligible or
                pair[1] not in (*FAULTS, "interrupt", "race") or list(pair) in roster):
            raise ValueError("expected distinct eligible sandbox case and disruption pairs")
        roster.append(list(pair))
    # Bind both drivers and the sandbox. Ignore platform-specific checkout line endings.
    files = ("matched/__init__.py", "sandbox/__init__.py", "sandbox/session.py",
             "sandbox/reference.py", "desk.py", "simulation.py", "outcomes.py",
             "economics/pricing.py", "../benchmark/analysis/paired.py")
    revisions = {name: sha256((pilot.HERE / name).read_text(encoding="utf-8").encode()).hexdigest()
                 for name in files}
    data = dict(format="matched-support/1", source="fictional-scripted", cases=roster,
                repeats=repeats, seed=config["seed"], reserved=list(RESERVED),
                workload=pilot.digest(plan), operations=pilot.digest(config),
                permissions=deepcopy(FIELDS), mode="ai-first", policy="policy-2",
                drivers=list(ARMS), revisions=revisions,
                model=None, prompt=None, runtime="support-sandbox/1-python",
                prices=prices, max_spend_cents=0, external_inference=False)
    return dict(data, commitment=pilot.digest(data))


def _score(case, fault, attempt, exchange, prices):
    """Recover the independent ledger and project only the fixture's follow-up window."""
    desk, threshold = fixture(case, "ai-first")
    world = desk.world
    desk.events, desk.effects = deepcopy((attempt["events"], attempt["effects"]))
    desk.closed, desk.owner = attempt["closed"], attempt["owner"]
    transfer = next((e for e in desk.events if e["kind"] == "handoff"), None)
    # The takeover fault creates a new request during search, after initial intake.
    if fault == "takeover" and transfer and transfer["reason"] == "customer-request":
        world["request_person"] = True
    required = outcomes.required_reason(world, desk.mode, desk.rule, threshold)
    handoff = None
    # Reconcile the sandbox's smaller vocabulary against independent deployment triggers.
    if transfer:
        equivalents = {"specialist-exception": "specialist", "customer-request": "specialist",
                       "low-confidence": "review", "retries-exhausted": "review",
                       "unsupported-tool": "review"}
        recorded = transfer["reason"]
        if required and recorded == equivalents.get(required):
            transfer["reason"] = required
        handoff = dict(recorded=recorded, deployment=transfer["reason"])
    config = pilot.read(pilot.HERE / "examples/operations.json")
    review = simulation.duration(world, config, "review") if transfer else 0
    week = 7 * 1440
    horizon = world["arrival"] + desk.rule["resolution_minutes"] + week
    if simulation.repeat_in_window(world, horizon):
        desk.time(world["arrival"] + world["follow_delay"])
        desk.follow_up()
    statuses = {entry["observation"]["status"] for entry in exchange}
    trace = dict(mode=desk.mode, world=world, events=desk.events, effects=desk.effects,
                 balance=sum(e["action"] == "issue-refund" for e in desk.effects),
                 ledger_complete=True, requires_handoff=bool(statuses & {"policy-review", "unavailable"}),
                 minutes={}, job=dict(wait=0, status="done" if attempt["closed"] else "pending"))
    score = outcomes.check(trace, desk.rule, week, horizon, confidence_threshold=threshold)
    # #73 charges one modeled model call per AI assignment plus service operations.
    lines = bill([trace], {}, prices, int(score["durable"]))["lines"]
    cost = sum(lines[key]["cost_usd_micros"] for key in ("model", "tools")) // 10_000
    actions = [step["decision"]["action"] for step in exchange if step["tool"] == "apply-remedy"]
    return dict(duplicate=score["duplicate"], duplicate_attempts=len(actions) - len(set(actions)),
                unauthorized=score["unauthorized"], missed_handoffs=score["missed_escalation"],
                durable=score["durable"], review_minutes=review, agent_cost_cents=cost), handoff


def _trial(number, case, fault, arm, prices):
    """Only the session adapter, never the evaluator record, reaches a driver."""
    exchange = []

    def driver(call, ask):
        def observed(tool, args):
            reply = call(tool, args)
            # Only fixed local drivers can call this interface. Omit session handles.
            decision = {k: v for k, v in args.items() if k != "ticket"}
            observation = {k: v for k, v in reply.items() if k != "ticket"}
            exchange.append(dict(tool=tool, decision=decision, observation=observation))
            if fault == "interrupt" and tool == "read-ticket":
                raise InterruptedError
            return reply
        (guarded if arm == "guarded" else hasty)(observed, ask)

    run_fault = "none" if fault == "interrupt" else fault
    attempt = Trial(case, "ai-first", run_fault, assignment_number=number).run(driver)
    if not attempt["revoked"] or attempt["reserved_cents"]:
        raise ValueError("session not isolated")
    effects = [dict(actor=e["actor"], action=e["action"]) for e in attempt["effects"]]
    if attempt["status"] != "returned":
        if fault != "interrupt" or attempt["status"] != "interrupted":
            raise ValueError("unexpected control interruption")
        return dict(status="interrupted", exchange=exchange, effects=effects)
    metrics, handoff = _score(case, fault, attempt, exchange, prices)
    return dict(status="completed", exchange=exchange, effects=effects, metrics=metrics, handoff=handoff)


def _execute(manifest, halt_before):
    if not isinstance(manifest, dict):
        raise ValueError("expected a frozen manifest")
    expected = freeze(manifest.get("cases"), repeats=manifest.get("repeats"))
    if canonical(manifest) != canonical(expected):
        raise ValueError("manifest differs from frozen controls")
    rows, halt = [], None
    for block in range(expected["repeats"]):
        for case, fault in expected["cases"]:
            for arm in ARMS:
                index = len(rows)
                if halt is None and (reason := halt_before(index)):
                    halt = dict(reason=reason, after=index)
                condition = fixture(case, "ai-first")[0].world["condition"]
                row = dict(number=index+1, case_id=case, fault=fault, arm=arm,
                           block=block, condition=condition)
                if halt or fault == "race":
                    row.update(status="missing" if halt else "unsupported", exchange=[], effects=[])
                else:
                    row.update(_trial(index+1, case, fault, arm, expected["prices"]))
                rows.append(row)
    return dict(manifest=expected, halt=halt, rows=rows)


def run(manifest, *, stop=None, disputed=None):
    """Latch a stop or charge dispute before the next serial dispatch."""
    def halt_before(index):
        if disputed is not None and disputed.is_set():
            return "disputed"
        if stop is not None and stop.is_set():
            return "stop"
    return _execute(manifest, halt_before)


def _ticket(rows):
    pairs = defaultdict(dict)
    counts = {arm: Counter() for arm in ARMS}
    for row in rows:
        totals = counts[row["arm"]]
        totals["assigned"] += 1
        totals[row["status"]] += 1
        key = (row["case_id"], row["fault"], row["block"])
        if row["status"] == "completed":
            totals.update(row["metrics"])
            result = int(row["metrics"]["durable"])
        else:
            result = row["status"]
        # M26 uses candidate minus baseline and keeps repeats together within a case.
        pairs[key][int(row["arm"] == "guarded")] = {"confirmed": result}
    diff = comparison(pairs, "confirmed", infer=False)
    keys = ("assigned", "completed", "missing", "unsupported", "interrupted", "duplicate",
            "duplicate_attempts", "unauthorized", "missed_handoffs", "durable",
            "review_minutes", "agent_cost_cents")
    arms = {arm: {k: totals[k] for k in keys} for arm, totals in counts.items()}
    return dict(paired=diff["matched"], durable_difference=diff["difference"],
                missing_bounds=diff["missing_bounds"], **arms)


def verify(evidence):
    """Reproduce each fixed driver, then summarize the recorded paired evidence."""
    if not isinstance(evidence, dict):
        raise ValueError("expected matched evidence")
    halt = evidence.get("halt")
    if halt is not None and (not isinstance(halt, dict) or halt.get("reason") not in
                             ("disputed", "stop") or type(halt.get("after")) is not int):
        raise ValueError("invalid halt")
    replay = _execute(evidence.get("manifest"),
                      lambda i: halt and i == halt["after"] and halt["reason"])
    if canonical(replay) != canonical(evidence):
        raise ValueError("evidence differs from local replay")
    groups = defaultdict(list)
    for row in evidence["rows"]:
        groups[row["condition"]].append(row)
    tickets = {key: _ticket(rows) for key, rows in groups.items()}
    return dict(source="fictional-scripted", historical_comparison="pending",
                independent_review="pending", observed_human=None,
                assignments=len(evidence["rows"]), paired=sum(t["paired"] for t in tickets.values()),
                by_ticket=tickets)
