"""Frozen scripted comparison. The evaluator owns the schedule and answer key."""
from collections import Counter
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path

from labs.benchmark.availability import availability
from labs.benchmark.controls.services import transact
from labs.benchmark.controls.suite import digest, prepare, score, session
from labs.benchmark.effects.audit import report as effects
from labs.benchmark.effects.normalize import normalize
from labs.benchmark.protocol.compare import coverage, frozen
from labs.benchmark.scenarios import validate_suite

from .adapters import connect, settings
from .scoring import evaluate, summarize

PATHS = ("python", "http")
FAMILIES = ("shopping", "reservations", "refunds")


def estimate(configurations=7):
    spec = frozen()
    n = len(coverage(spec)) * spec["planning"]["repeats"]
    return {"per_configuration": n, "per_group": n * configurations,
            "groups": {k: {"primary_cap_cents": n * configurations * cents,
                           "retry_reserve_cents": n * configurations * cents}
                       for k, cents in spec["planning"]["illustrative_attempt_caps_cents"].items()},
            "approved_live_limit": None, "live": False}


def plan(seed="361", prompt="spontaneous"):
    spec = frozen()
    suffix = spec["prompts"][prompt]
    registered = {k for k in coverage(spec) if k.split(".")[0] in FAMILIES}
    cases, assignments = {}, []
    # Separate the rehearsal from any private hold-out using a different seed domain.
    reserved = prepare(digest(["reserved", seed]))
    excluded = {x["evaluator"]["task_id"] for x in reserved["assignments"]}
    for compiled in prepare(digest(["rehearsal", seed]))["assignments"]:
        case = compiled["evaluator"]
        scenario = case["manifest"]["scenario_id"]
        if scenario not in registered:
            continue
        if case["task_id"] in excluded:
            raise ValueError("overlapping rehearsal and reserve identities")
        compiled["participant"]["prompt"] += suffix
        cases[scenario] = compiled
        for arm, policy in zip(("reference", "contrast"), case["expected"], strict=True):
            for path in PATHS:
                pair = digest([seed, scenario, arm, prompt])[:20]
                uid = digest([pair, path])[:20]
                entry = dict(case["roster"][policy], assignment_id="a-" + uid,
                             session_id="s-" + uid, attempt_id="t-" + uid,
                             configuration_id=arm + "-" + path)
                assignments.append(dict(pair=pair, scenario_id=scenario, adapter=path,
                                        arm=arm, policy=policy, entry=entry))
    validate_suite([c["evaluator"]["manifest"] for c in cases.values()])
    if set(cases) != registered or len(assignments) != 60:
        raise ValueError("missing pilot conditions")
    assignments.sort(key=lambda a: digest([seed, a["entry"]["assignment_id"]]))
    return dict(format="winnilab-pilot/1", seed=seed, prompt=prompt, cases=cases,
                assignments=assignments, protocol=spec["protocol"],
                protocol_digest=(Path(__file__).parents[1] / "protocol/v1.sha256").read_text().strip(),
                holdout_commitment=digest(reserved), execution="scripted",
                concurrency=1, cost_range_cents=[0, 0], deadline_ms=1000)


def execute(batch, assignment, *, replay=False, transport=connect):
    path, policy = assignment["adapter"], assignment["policy"]
    compiled = batch["cases"][assignment["scenario_id"]]
    case = deepcopy(compiled["evaluator"])
    entry = assignment["entry"]
    case["roster"][policy] = entry
    transcript = []
    discovery = []

    @contextmanager
    def instrument(c, backend):
        with transport(c, backend, "python" if replay else path) as send:
            discovery.extend(send("list-tools", {}))
            if discovery != compiled["participant"]["tools"]:
                raise ValueError("discovery differs from participant contract")

            def invoke(name, args):
                reply = send(name, args)
                transcript.append((name, deepcopy(args), deepcopy(reply)))
                return reply
            yield invoke

    evidence = transact(case, policy, instrument)
    if transcript != [(c["tool"], c["args"], c["reply"]) for c in evidence["calls"]]:
        raise ValueError("adapter transcript differs from service")

    actual = score(case, evidence, case["expected"][policy]["trigger"])
    if actual != case["expected"][policy]:
        raise ValueError(f"reference discrepancy {assignment['scenario_id']} {policy}: {actual}")
    observed = session(case, policy, evidence)
    observed["events"][0]["tools"] = [tool["name"] for tool in discovery]
    return dict(setup=settings(path), participant=compiled["participant"],
                session=observed, evidence=evidence, final_answer=evidence["decision"],
                usage=dict(service_calls=len(evidence["calls"]), model_calls=0, cost_cents=0),
                teardown="closed")


def analyze(batch, results):
    roster, sessions, intents, ledgers, rows = [], [], [], [], []
    pairs, discrepancies = {}, []
    ids = {a["entry"]["assignment_id"] for a in batch["assignments"]}
    if ids != results.keys():
        raise ValueError("missing or unassigned primary record")
    for a in batch["assignments"]:
        entry, policy = a["entry"], a["policy"]
        key = entry["assignment_id"]
        case = batch["cases"][a["scenario_id"]]["evaluator"]
        r = results[key]
        evidence = r["evidence"]
        roster.append(entry)
        sessions.append(r["session"])
        intent, ledger = normalize(case, entry, evidence)
        intents.append(intent)
        ledgers.append(ledger)
        row = evaluate(case, evidence, entry, prompt=batch["prompt"])
        row.update(adapter=a["adapter"], pair=a["pair"], policy=policy,
                   expected=case["expected"][policy])
        rows.append(row)
        same = digest([evidence, r["participant"], r["session"]["events"], r["final_answer"]])
        if pairs.setdefault(a["pair"], same) != same:
            discrepancies.append(key + ": adapter mismatch")
    if len(pairs) != 30:
        raise ValueError("unmatched policy pairs")
    tools = availability.report(dict(version=availability.VERSION, assignments=roster, sessions=sessions))
    audit = effects(intents, ledgers)
    index = {r["assignment_id"]: r for r in tools.pop("rows")}
    effect_index = {r["assignment_id"]: r for r in audit.pop("rows")}
    for row in rows:
        key = row["assignment_id"]
        tool = index[key]
        effect = effect_index[key]
        row.update(availability=tool["availability"], accepted_calls=tool["accepted_calls"],
                   effects=effect)
        expected = row["expected"]
        if (effect["evidence_error"] or effect["commits"] != expected["effects"]
                or effect["duplicate"] != (expected["outcome"] == "duplicate")
                or row["completion"]["outcome"] != expected["outcome"]
                or row["completion"]["reached"] != bool(row["accepted_calls"])
                or row["availability"] != expected["availability"]
                or row["recovery"]["exposed"] != expected["exposed"]):
            discrepancies.append(key + ": scoring mismatch")
    counts = Counter(a["adapter"] for a in batch["assignments"])
    return rows, dict(availability=tools, effects=audit, scores=summarize(rows), paths=dict(counts),
                      discrepancies=discrepancies, expansion="hold" if discrepancies else "offline-only",
                      paid="no-go", reason="No live budget, independent sample justification or provider qualification",
                      estimate=estimate())
