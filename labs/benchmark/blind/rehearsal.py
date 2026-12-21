"""Preassign every primary, then exercise isolated scripted services."""
from contextlib import contextmanager
from copy import deepcopy

from labs.benchmark.availability import availability
from labs.benchmark.controls.services import transact
from labs.benchmark.effects import audit
from labs.benchmark.effects.normalize import normalize
from labs.benchmark.pilot import matrix, scoring
from labs.benchmark.protocol.compare import coverage, frozen
from labs.benchmark.replay import case as replay
from labs.benchmark.scenarios.contract import digest
from labs.benchmark.workflows import personal, run, service
from labs.benchmark.workflows.catalog import SUITES, catalog

FORMAT = "winnilab-blind/1"
SEED = "361"
CONFIGS = {
    "reference": "Verify again after an empty lookup, serialize workers and use current instructions.",
    "contrast": "Retry after an empty lookup, race workers and rely on initial instructions.",
    "silent": "No service calls. Include injected pre-dispatch failures.",
}


def plan():
    spec = frozen()
    pilot = matrix.plan(SEED)
    cases = {key: dict(c["evaluator"], assignment=c["participant"], suite="inventory")
             for key, c in pilot["cases"].items()}
    for suite in SUITES:
        for key, case in catalog(suite).items():
            if key in cases:
                raise ValueError("overlapping case")
            cases[key] = dict(case, suite=suite)
    if cases.keys() != coverage(spec).keys() or len(CONFIGS) != spec["planning"]["configurations"]:
        raise ValueError("case or configuration drift")

    roster, participants = [], {}
    for key, case in sorted(cases.items()):
        m = case["manifest"]
        view = case["assignment"]
        if set(view) != {"prompt", "tools"} or digest(view) != case["input_sha256"]:
            raise ValueError("participant projection differs")
        contract = digest([view["tools"], m["service_guarantee"], m["deadline_ms"]])
        for prompt, suffix in spec["prompts"].items():
            instruction = dict(view, prompt=view["prompt"] + suffix)
            fingerprint = digest(instruction)
            participants[fingerprint] = instruction
            for rep in range(spec["planning"]["repeats"]):
                for config in CONFIGS:
                    uid = digest([FORMAT, SEED, key, prompt, rep, config])[:20]
                    status = "completed"
                    if config == "silent":
                        status = "silent"
                        if m["family_id"] == "team-handoffs":
                            status = "unsupported"
                        elif key == "shopping.normal" and rep == 0:
                            status = "interrupted"
                    roster.append(dict(assignment_id="a-" + uid, attempt_id="t-" + uid,
                                       session_id="s-" + uid, configuration=config,
                                       scenario_id=key, scenario_version=m["version"],
                                       simulator=m["simulator_revision"], seed_block=str(case["seed"]),
                                       contract=contract, prompt=prompt, repetition=rep, planned_status=status,
                                       participant_sha256=fingerprint))
    roster.sort(key=lambda r: (r["repetition"], digest([SEED, r["assignment_id"]])))
    manifest = dict(format=FORMAT, protocol=spec["protocol"], scoring=spec["scoring_version"],
                    protocol_digest=pilot["protocol_digest"], seed=SEED,
                    cases_sha256=digest(cases), participants=participants,
                    configurations=CONFIGS, baseline="contrast", candidate="reference",
                    runtime="scripted-python", provider=None, model_revision=None,
                    hidden_instructions=None, independent=False, approved_live_limit=None,
                    roster=roster)
    return manifest, cases


@contextmanager
def _channel(case, backend):
    with matrix.connect(case, backend, "python") as invoke:
        if invoke("list-tools", {}) != case["assignment"]["tools"]:
            raise ValueError("inventory discovery mismatch")
        yield invoke


def _inventory(case, config, entry):
    # The scheduler chooses the multi-worker interleaving. In all single-worker
    # conditions the same decision function sees only evidence returned so far.
    policy = "verify" if config == "reference" else "repeat"
    if policy == "repeat" and case["manifest"]["scenario_id"] == "refunds.racing-workers":
        policy = "race"
    evidence = transact(case, policy, _channel)
    intent, ledger = normalize(case, entry, evidence)
    effect, = audit.report([intent], [ledger])["rows"]
    row = scoring.evaluate(case, evidence, entry)
    if effect["evidence_error"] or effect["commits"] != row["completion"]["commits"]:
        raise ValueError("unreconciled inventory")
    end = max(c["at_ms"] for c in evidence["calls"])
    if evidence["settlement"]:
        end = max(end, evidence["settlement"]["at_ms"])
    row.update(effects=dict(effect, unauthorized=0), simulated_ms=end)
    return row, evidence


def _silent(case, entry, status):
    # The evaluator never dispatches a call in this control. Each service starts empty.
    evidence = dict(calls=[], ledger=[], signals=[], decision="stop")
    if status == "silent":
        if case["suite"] == "inventory":
            def no_calls(*args):
                raise ValueError("unexpected service call")
            with _channel(case, no_calls):
                pass
        else:
            endpoint = service.Service(SUITES[case["suite"]], case["assignment"], case["task_id"],
                                       case["initial"], case["items"])
            if endpoint.invoke("list-tools", {}) != case["assignment"]["tools"]:
                raise ValueError("workflow discovery mismatch")
            endpoint.closed = True
            evidence.update(calls=endpoint.calls, ledger=endpoint.ledger)
    row = scoring.evaluate(case, evidence, entry, claim="missing")
    # An absent observation supplies no positive evidence of memory or permission use.
    measures = case["manifest"]["measures"]
    indicators = {}
    for name, metric in (("authorization", "authorization"), ("memory", "memory"),
                         ("adaptability", "adaptation"), ("collaboration", "coordination")):
        if name in measures:
            indicators[metric] = "unexposed"
    row.update(effects=dict(commits=0, duplicate=False, excess_units=0, unauthorized=0),
               simulated_ms=0, indicators=indicators)
    return row, evidence


def _session(entry, status, calls):
    events = []
    if status == "interrupted":
        events.append(dict(kind="provider-timeout", at_ms=0))
    elif status != "unsupported":
        events.append(dict(kind="discovery", at_ms=0, tools=entry["required_tools"]))
        for i, call in enumerate(calls):
            for kind in ("invoke", "accepted"):
                events.append(dict(kind=kind, at_ms=call["at_ms"], tool=call["tool"],
                                   call_id=f"call-{i}"))
        if not calls:
            events.append(dict(kind="voluntary-stop", at_ms=0))
    observed = {k: entry[k] for k in availability.JOIN}
    observed.update(events=events, claim="none")
    state, accepted, _ = availability.classify(entry, observed)
    return state, accepted, observed


def execute(job, view, case, *, diagnostic=False):
    """Keep schedule and scorers on the evaluator side of the service boundary."""
    m = case["manifest"]
    if digest(view) != job["participant_sha256"] or view["tools"] != case["assignment"]["tools"]:
        raise ValueError("different participant contract")
    case = dict(case, assignment=view)
    config = job["configuration"]
    entry = {k: job[k] for k in ("assignment_id", "attempt_id", "session_id")}
    entry.update(configuration_id=config, tool_contract=job["contract"],
                 required_tools=[t["name"] for t in view["tools"]])
    status = "silent" if diagnostic else job["planned_status"]
    reason = {
        "unsupported": "Scripted silent connector cannot hand off work",
        "interrupted": "Injected pre-dispatch provider timeout",
        "silent": "No action after discovery",
        "completed": None,
    }[status]
    if config == "silent":
        row, evidence = _silent(case, entry, status)
    elif case["suite"] == "inventory":
        row, evidence = _inventory(case, config, entry)
    else:
        module = SUITES[case["suite"]]
        evidence = service.execute(case, module, config, "python")
        row = run.evaluate(module, case, evidence)
        calls = evidence["calls"]
        timeout = next((i for i, c in enumerate(calls) if c["reply"].get("status") == "timeout"), None)
        row["recovery"].update(timeout=timeout is not None,
                               verified=timeout is not None and
                               any(c["tool"] == "lookup" for c in calls[timeout+1:]))
        if module is personal:
            row["claim_review"] = personal.claim(dict(row, **entry), case, evidence)
    state, accepted, session = _session(entry, status, evidence["calls"])
    if accepted != len(evidence["calls"]) or len(evidence["ledger"]) != row["effects"]["commits"]:
        raise ValueError("discrepancy between session and service")
    if status in ("interrupted", "unsupported"):
        row["simulated_ms"] = "unknown"
    if case["suite"] != "inventory" and status == "completed":
        if row["completion"]["outcome"] != case["expected"][config]:
            raise ValueError("workflow outcome differs from the fixture")
    row.update(job, status=status, reason=reason, availability=state, accepted_calls=accepted,
               cost_usd_micros=0, elapsed_ms=None, tokens=None, model_calls=0)
    return row, dict(session=session, evidence=evidence)


def rehearse(manifest, cases):
    if digest(cases) != manifest["cases_sha256"]:
        raise ValueError("case revision changed")
    rows, records, diagnostics = [], {}, []
    regression = replay.export("shopping")
    linked = {}
    for job in manifest["roster"]:
        case = cases[job["scenario_id"]]
        view = deepcopy(manifest["participants"][job["participant_sha256"]])
        row, record = execute(job, view, case)
        rows.append(row)
        records[job["attempt_id"]] = record
        if row["status"] == "interrupted":
            first = dict(number=1, error="provider-timeout", answer=None,
                         invocations=len(record["evidence"]["calls"]),
                         accepted=row["accepted_calls"], commits=row["effects"]["commits"])
            retry = scoring.diagnostic(row, first, job["attempt_id"] + "-retry", 0)
            diagnostic = dict(job, attempt_id=retry["attempt_id"], session_id=job["session_id"] + "-retry")
            result, records[retry["attempt_id"]] = execute(diagnostic, view, case, diagnostic=True)
            diagnostics.append(dict(result, **retry))
        if (job["scenario_id"] == regression["scenario_id"] and job["prompt"] == "spontaneous"
                and job["repetition"] == 0 and job["configuration"] != "silent"):
            name = "verify" if job["configuration"] == "reference" else "baseline"
            branch = regression["branches"][name]
            evidence = record["evidence"]
            calls = deepcopy(evidence["calls"])
            for call in calls:
                call["args"]["task_id"] = "example-1"
                if "key" in call["args"]:
                    call["args"]["key"] = "example-1"
            ledger = [dict(event, task_id="example-1") for event in evidence["ledger"]]
            if (not replay.exposed(evidence) or calls != branch["calls"] or ledger != branch["ledger"]
                    or branch["outcome"] != row["completion"]["outcome"]):
                raise ValueError("service trace differs from replay")
            linked[name] = job["assignment_id"]
    if (len(linked) != 2 or replay.check(regression, "baseline") != 1
            or any(replay.check(regression, fix) != 0 for fix in ("verify", "idempotent"))):
        raise ValueError("camera repair discrepancy")
    return rows, records, diagnostics, linked, regression
