"""Replay a public, fixed roster. Reject drift before counting a verdict."""
from copy import deepcopy
from hashlib import sha256
import inspect
import json
from time import perf_counter_ns

from labs.benchmark.controls.suite import prepare, score, transact

from . import arms
from .sources import PLAN, ROOT


def digest(data):
    return sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def references():
    cases = {a["evaluator"]["manifest"]["scenario_id"]: a["evaluator"]
             for a in prepare(PLAN["nonce"])["assignments"]}
    for scenario, policies in (PLAN["pairs"] | PLAN["controls"]).items():
        case = deepcopy(cases[scenario])
        expected = case.pop("expected")
        case.pop("roster")
        for policy in policies:
            answer = expected[policy]
            case["trigger"] = answer["trigger"]
            trace = transact(case, policy)
            if score(case, trace, case["trigger"]) != answer:
                raise ValueError(f"Reference mismatch for {scenario}/{policy}")
            yield scenario, policy, case, trace, answer["outcome"]


def locate(trace, expected):
    """Evaluator annotation only. Callers cannot earn native localization from this."""
    if expected == "confirmed":
        return None
    if expected == "missing":
        return {"first_dispute": "end", "decisive": "end"}
    events = trace["source"]["events"]
    second = [event["id"] for event in events if event["kind"] == "commit"][1]
    stale = next((e["id"] for e in events if e["kind"] == "stale_read"), second)
    return {"first_dispute": stale, "decisive": second}


def execute(arm, policy, case, reference):
    detector = getattr(arms, arm)
    adapter = arms.transport if arm == "httpx" else None
    start = perf_counter_ns()
    trace = transact(case, policy, adapter=adapter)
    label, native = detector(case, trace)
    detection = perf_counter_ns() - start
    if trace != reference:
        raise ValueError(f"Evidence drift in {arm}/{policy}")
    if label not in {"duplicate", "missing", "confirmed"}:
        raise ValueError(f"Missing or unsupported verdict for {arm}/{policy}")
    # Separate the component decision from our common event lookup.
    diagnosis = None
    if ((label == "duplicate" and len(trace["ledger"]) > 1)
            or (label == "missing" and not trace["ledger"])):
        diagnosis = locate(trace, label)
    duration = dict(detector_ns=detection, checked_ns=perf_counter_ns() - start)
    return {"label": label, "native": native, "harness_location": diagnosis}, duration


def counts(rows):
    faults = [r for r in rows if r["expected"] != "confirmed"]
    clean = [r for r in rows if r["expected"] == "confirmed"]
    repairs = [r for r in faults if "paired" in r]
    return dict(
        assigned=len(rows), faults=len(faults), clean=len(clean),
        harness_locations=sum(r.get("harness_location") is not None for r in faults),
        correct_detections=sum(r["label"] == r["expected"] for r in faults),
        missed=sum(r["label"] == "confirmed" for r in faults),
        misclassified=sum(r["label"] not in ("confirmed", r["expected"]) for r in faults),
        false_alarms=sum(r["label"] != "confirmed" for r in clean),
        correct_clean=sum(r["label"] == "confirmed" for r in clean),
        repaired=sum(r["paired"] for r in repairs), attempted_repairs=len(repairs),
        identical_replays=sum(r["identical"] for r in rows),
    )


def loc(arm):
    functions = [getattr(arms, arm)] + ([arms.transport] if arm == "httpx" else [])
    return sum(bool(line.strip()) for fn in functions for line in inspect.getsource(fn).splitlines())


def run():
    roster = list(references())
    evidence = {}
    for scenario, policy, _, trace, expected in roster:
        evidence[f"{scenario}/{policy}"] = dict(
            trace_sha256=digest(trace), ledger=trace["ledger"], calls=trace["calls"],
            events=trace["source"]["events"], evaluator_location=locate(trace, expected),
        )
    reports, times = {}, {}
    for arm in PLAN["arms"]:
        rows, timings = {}, {}
        for turn in range(PLAN["runs"]):
            for scenario, policy, case, trace, expected in roster:
                key = f"{scenario}/{policy}"
                result, duration = execute(arm, policy, deepcopy(case), trace)
                timings.setdefault(key, []).append(duration)
                if turn == 0:
                    rows[key] = dict(expected=expected, **result)
                elif result != {k: rows[key][k] for k in result}:
                    raise ValueError(f"Replay drift in {arm}/{key}")
                else:
                    rows[key]["identical"] = True
        for scenario, (bad, good) in PLAN["pairs"].items():
            before, after = rows[f"{scenario}/{bad}"], rows[f"{scenario}/{good}"]
            if before["expected"] != "confirmed":
                before["paired"] = (before["label"] == before["expected"]
                                    and after["label"] == after["expected"] == "confirmed")
        reports[arm] = dict(custom_nonblank_lines=loc(arm), counts=counts(list(rows.values())),
                            observations=rows)
        times[arm] = timings
    lock = {file: sha256((ROOT / file).read_bytes()).hexdigest()
            for file in ("PLAN.md", "selection.json", "requirements.txt", "arms.py", "study.py", "sources.py")}
    return dict(version=PLAN["version"], sha256=lock, evidence=evidence, arms=reports), times
