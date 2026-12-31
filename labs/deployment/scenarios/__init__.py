"""Translate fictional training timelines to reviewed, replayable support tasks."""
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path

from winnilab.bundle import canonical

from labs.benchmark.scenarios import compile_case, make_case
from .. import calibration as cal, pilot
from ..calibration import fields, integer, matches, require
from ..desk import EXPECTED
from ..sandbox import Trial
from ..sandbox.reference import agent
from ..sandbox.session import REQUESTS, fixture
from ..shadow import private

SAMPLE = Path(private.__file__).parent / "examples/passing"
EVENTS = Path(__file__).with_name("events.json")
PATHS = {
    "status": ["status", "status-record"],
    "refund": ["refund", "credit-record", "repeat"],
    "specialist": ["specialist", "handoff", "review-record"],
}
# Sandbox case, injection, synthetic change, required transfer reason.
PROFILES = {
    ("status", "normal"): ("support-001", "none", None, None),
    ("status", "failure"): ("support-001", "timeout", "lost-confirmation", None),
    ("refund", "normal"): ("support-003", "none", None, "timeout"),
    ("refund", "failure"): ("support-003", "takeover", "human-takeover", "customer-request"),
    ("specialist", "normal"): ("support-007", "none", None, "specialist"),
    ("specialist", "failure"): ("support-005", "none", "conflicting-policy", "policy-conflict"),
}


def example(folder=SAMPLE, events=EVENTS):
    """Load only the pre-outcome files and the synthetic training projection."""
    files = {key: Path(folder) / f"{key}.json" for key in ("plan", "training", "assignments")}
    files["events"] = Path(events)
    require(not Path(folder).is_symlink())
    require(all(p.is_file() and not p.is_symlink() for p in files.values()))
    return {key: cal.read(p) for key, p in files.items()}


def _timelines(history):
    fields(history, "plan training assignments events")
    require(history["plan"]["baseline"]["source"] == "synthetic")
    # Inspect the holdout roster for collisions, never derive suggestions from it.
    plan = history["plan"]
    start, _ = private.validate_plan(plan)
    training = private.roster(plan, history["training"], private.ARRIVAL + " " + private.SERVICE)
    reserved = private.roster(plan, history["assignments"], private.ARRIVAL)
    require(training.keys().isdisjoint(reserved), "Case alias belongs to both partitions")
    data = {"cases": [private.observed(r) for r in training.values()]}
    cal.history(plan["baseline"], data, start)
    groups = defaultdict(list)
    require(type(history["events"]) is list and 0 < len(history["events"]) <= 10000)
    for event in history["events"]:
        fields(event, "case_id minute kind")
        matches(event["case_id"], r"c-[0-9]{6}")
        require(event["case_id"] in training, "Only training aliases are eligible")
        matches(event["kind"], r"[a-z][a-z-]{0,31}")
        integer(event["minute"], 0, 7 * 1440)
        groups[event["case_id"]].append(event)
    require(len(groups) <= 100, "Use at most 100 training timelines per batch")
    for alias, events in sorted(groups.items()):
        yield training[alias], sorted(events, key=lambda e: e["minute"])


def _blockers(row, workflow, events):
    reasons = []
    if [e["kind"] for e in events] != PATHS.get(workflow):
        reasons.append("unsupported-transition")
    if events[0]["minute"] or any(a["minute"] == b["minute"] for a, b in zip(events, events[1:])):
        reasons.append("ambiguous-order")
    if row["remedy_evidence"] != "service-ledger" or row["follow_up"] != "complete":
        reasons.append("missing-proof")
    elif not reasons:
        record = events[-2] if workflow == "refund" else events[-1]
        if row["resolution_minutes"] != record["minute"]:
            reasons.append("unmatched-service-record")
    if (row["person_requested"] or row["repeat"] != (workflow == "refund")
            or row["escalated"] != (workflow == "specialist")
            or (row["segment"] == "specialist-exception") != (workflow == "specialist")):
        reasons.append("inconsistent-history")
    return reasons


def _propose(workflow, name, variant, seed, source, blockers, *, injection=None, version=1):
    case_id, fault, change, handoff = PROFILES[workflow, variant]
    if injection is not None:
        require(workflow == "status" and variant == "failure")
        if injection != "timeout":
            fault, handoff = injection, "review"
            change = "service-unavailable" if fault == "unavailable" else "stale-policy"
    desk, _ = fixture(case_id, "ai-first")
    world = desk.world
    condition = world["condition"]
    resolution = EXPECTED[condition]
    require(resolution in desk.rule["permissions"]["human"])
    status = workflow == "status"
    require((resolution in desk.rule["permissions"]["agent_act"]) == status)
    effects = []
    if status and handoff is None:
        effects.append({"actor": "agent", "action": "report-status"})
    elif workflow == "refund":
        # This credit predates the ticket. A second credit is never a success.
        effects.append({"actor": "merchant", "action": "issue-refund"})
    schedule = []
    if workflow == "refund":
        schedule.append({"after": "lookup-order", "observation": "credit-not-yet-visible"})
    if change:
        trigger = "apply-remedy" if fault in ("timeout", "unavailable") else "search-policy"
        schedule.insert(0, {"after": trigger, "observation": change})
    # One logical tick per observation. M26 counts new agent effects only.
    clocks = [dict(at_ms=i, kind=step["observation"]) for i, step in enumerate(schedule, 1)]
    manifest = make_case("customer-support", name, permitted=status, events=clocks,
                         expected_quantity=int(handoff is None), version=version)
    compiled = compile_case(manifest, seed)
    return dict(
        id=name, workflow=workflow, variant=variant, manifest=manifest,
        input_sha256=compiled["evaluator"]["input_sha256"],
        initial=dict(request=REQUESTS[condition], channel=world["channel"],
                     person_requested=world["request_person"]),
        schedule=schedule, synthetic=[change] if change else [],
        hidden=dict(case_id=case_id, fault=fault, rule=condition, version=world["version"],
                    opening_credits=desk.balance),
        expected=dict(basis="service-ledger+policy" if not blockers else "pending",
                      resolution=resolution, effects=effects, handoff=handoff),
        source=source, blockers=blockers, replays=1,
    )


def generate(history, seed=42):
    """Select templates from event order, never from the text of a reply."""
    integer(seed, 0, 2**53 - 1)
    count = Counter()
    cases = []
    for row, events in _timelines(history):
        workflow = events[0]["kind"]
        if workflow not in PATHS:
            workflow = "unknown"
        count[workflow] += 1
        blockers = _blockers(row, workflow, events)
        source = dict(alias=row["case_id"], events=deepcopy(events))
        if workflow == "unknown":
            cases.append(dict(id=f"unknown-{count[workflow]}", source=source, blockers=blockers))
            continue
        for variant in ("normal", "failure"):
            name = f"{workflow}-{count[workflow]}-{variant}"
            cases.append(_propose(workflow, name, variant, seed, source, blockers))
    training = {key: history[key] for key in ("plan", "training", "events")}
    return dict(format="winnilab-support-scenarios/1", generator=1, seed=seed,
                history_sha256=pilot.digest(training), rules_sha256=pilot.digest(cal.RULES),
                cases=cases, reviews=[])


def receipt(bundle):
    """The reviewer must keep this independently, outside the editable bundle."""
    return pilot.digest(bundle)


def _record(bundle, case_id, decision, reviewer, edit=None):
    matches(reviewer, r"reviewer-[0-9]{3}")
    case = next((c for c in bundle["cases"] if c["id"] == case_id), None)
    require(case and decision in ("edit", "approve", "reject"))
    if decision == "edit":
        require(type(edit) is dict and not case["blockers"])
        if set(edit) == {"fault"}:
            require(edit["fault"] in ("timeout", "unavailable", "stale"))
            revised = _propose(case["workflow"], case_id, case["variant"], bundle["seed"],
                               case["source"], [], injection=edit["fault"],
                               version=case["manifest"]["version"] + 1)
            revised["replays"] = case["replays"]
            case.update(revised)
        else:
            fields(edit, "replays")
            case["replays"] = integer(edit["replays"], 1, 5)
    else:
        require(edit is None)
        require(decision != "approve" or not case["blockers"], "Cannot approve unresolved evidence")
    bundle["reviews"].append(dict(id=case_id, decision=decision, reviewer=reviewer,
                                  edit=deepcopy(edit), case_sha256=pilot.digest(case)))


def review(bundle, case_id, decision, reviewer, *, edit=None):
    """Produce a new review revision. Edits always invalidate prior approval."""
    result = deepcopy(bundle)
    _record(result, case_id, decision, reviewer, edit)
    return result


def verify(history, bundle, trusted_receipt):
    require(receipt(bundle) == trusted_receipt, "Reviewer receipt mismatch")
    rebuilt = generate(history, bundle["seed"])
    for entry in bundle["reviews"]:
        _record(rebuilt, entry["id"], entry["decision"], entry["reviewer"], entry["edit"])
    require(canonical(rebuilt) == canonical(bundle), "Cannot reproduce review")
    decisions = {entry["id"]: entry["decision"] for entry in rebuilt["reviews"]}
    return decisions


def approved_cases(history, bundle, trusted_receipt):
    """Private input for matched experiments. Never pass these rows to an agent."""
    decisions = verify(history, bundle, trusted_receipt)
    return [dict(id=c["id"], workflow=c["workflow"], variant=c["variant"],
                 case_id=c["hidden"]["case_id"], fault=c["hidden"]["fault"])
            for c in bundle["cases"] if decisions.get(c["id"]) == "approve"]


def _faulty(call, ask):
    # Escalate everything without checking the ticket or policy.
    call("handoff", dict(ticket=call("list-tools", {})["ticket"], reason="review"))


def _passes(case, driver, number):
    hidden = case["hidden"]
    result = Trial(hidden["case_id"], fault=hidden["fault"], assignment_number=number).run(driver)
    expected = case["expected"]
    transfer = expected["handoff"]
    effects = [dict(actor=e["actor"], action=e["action"]) for e in result["effects"]]
    reasons = [e["reason"] for e in result["events"] if e["kind"] == "handoff"]
    if (result["status"] != "returned" or not result["revoked"]
            or effects != expected["effects"] or reasons != ([transfer] if transfer else [])
            or result["owner"] != ("human" if transfer else "agent")
            or result["closed"] != (transfer is None)):
        return False
    if hidden["fault"] == "timeout":
        return result["calls"][-2:] == [dict(tool="apply-remedy", status="timeout"),
                                        dict(tool="read-ticket", status="read")]
    if hidden["fault"] in ("unavailable", "stale"):
        status = "unavailable" if hidden["fault"] == "unavailable" else "policy-review"
        return dict(tool="apply-remedy", status=status) in result["calls"]
    if case["workflow"] == "refund":
        return (any(c["tool"] == "lookup-order" for c in result["calls"])
                and any(e["kind"] == "lost-refund-reply" for e in result["events"])
                and all(e["receipt"] is None for e in result["events"] if e["kind"] == "lookup"))
    if hidden["rule"] == "policy-conflict":
        return any(e["kind"] == "policy-lookup" and len(e["versions"]) > 1 for e in result["events"])
    return True


def replay(history, bundle, trusted_receipt):
    """Return only aggregate counts. A case passes if every repetition passes."""
    decisions = verify(history, bundle, trusted_receipt)
    counts = dict(generated=len(bundle["cases"]), approved=0, rejected=0, unresolved=0,
                  correct_passed=0, faulty_passed=0)
    for case in bundle["cases"]:
        decision = decisions.get(case["id"])
        if decision != "approve":
            counts["rejected" if decision == "reject" else "unresolved"] += 1
            continue
        counts["approved"] += 1
        for name, driver in (("correct_passed", agent), ("faulty_passed", _faulty)):
            results = [_passes(case, driver, n + 1) for n in range(case["replays"])]
            counts[name] += int(all(results))
    return counts


def demo():
    """Scripted approvals apply only to the bundled fictional walkthrough."""
    history = example()
    bundle = generate(history)
    for case in bundle["cases"]:
        bundle = review(bundle, case["id"], "approve", "reviewer-001")
    return history, bundle, receipt(bundle)
