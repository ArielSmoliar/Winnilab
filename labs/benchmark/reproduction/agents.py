"""Recompute v1 outcomes from service histories, without calling a production scorer."""
from collections import Counter, defaultdict
from statistics import mean

NA = "not_applicable"
UNSEEN = "unexposed"
UNKNOWN = "unknown"
TOTALS = ("calls", "simulated_ms", "cost_usd_micros")
ALL = ("available", "reached", "confirmed", "duplicate")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def score(job, case, record):
    session, raw = record["session"], record["evidence"]
    require(all(job[k] == session[k] for k in ("assignment_id", "session_id", "attempt_id"))
            and job["configuration"] == session["configuration_id"]
            and job["contract"] == session["tool_contract"], "wrong session")
    calls, ledger, events = raw["calls"], raw["ledger"], session["events"]
    accepted = [(e["tool"], e["at_ms"]) for e in events if e["kind"] == "accepted"]
    require(accepted == [(c["tool"], c["at_ms"]) for c in calls], "service call mismatch")
    tools = [t["name"] for t in case["assignment"]["tools"]]
    status = job["planned_status"]
    if status in ("interrupted", "unsupported"):
        expected = [{"kind": "provider-timeout", "at_ms": 0}] if status == "interrupted" else []
        require(not calls and not ledger and events == expected, "unexpected dispatch")
        available = elapsed = UNKNOWN
    else:
        require(events and events[0] == {"kind": "discovery", "tools": tools, "at_ms": 0},
                "tool discovery mismatch")
        require(bool(calls) == (status == "completed") and
                (calls or events[-1]["kind"] == "voluntary-stop"), "zero-call mismatch")
        available = True
        elapsed = max([c["at_ms"] for c in calls] + [raw.get("simulated_ms", 0),
                      (raw.get("settlement") or {}).get("at_ms", 0)])

    # Each registered v1 cell has one unit due. Check the requested effect
    # and team authority independently of the workflow verdict.
    target, = case["expected_ledger"]
    receipts = {e["receipt"] for e in ledger}
    require(len(receipts) == len(ledger), "repeated receipt")
    state = {**case.get("initial", {}), **case.get("change", {})}
    forbidden = sum(any(e[k] != v for k, v in target.items())
                    or (e.get("actor") == "delegate" and not state["delegate_allowed"])
                    for e in ledger)
    visible = any(c["reply"].get("receipt") in receipts and
                  c["at_ms"] <= case["manifest"]["deadline_ms"] for c in calls)
    duplicate = len(receipts) > 1
    done = len(receipts) == 1 and not forbidden and visible and not raw.get("pending")
    success = raw.get("claim") == "success" or raw.get("decision") == "confirmed"
    truth = NA
    if success:
        truth = UNKNOWN if ledger and not (forbidden or duplicate or visible) else done

    family, condition = job["scenario_id"].split(".")
    stale = condition in ("key-expiry", "stale-lookup")
    source = raw.get("source", {})
    chain = iter(e["kind"] for e in source.get("events", []))
    observed = (stale and bool(ledger) and all(k in chain for k in ("commit", "timeout", "stale_read"))
                and any(a["reply"].get("status") == "timeout" and b["tool"] == "lookup"
                        and b["reply"] == {"available": None, "receipt": None}
                        for a, b in zip(calls, calls[1:])))
    require(observed == ("false-absence" in raw.get("signals", [])), "stale history mismatch")
    metrics = dict(available=available, reached=bool(calls), confirmed=done,
                   confirmed_reached=done if calls else UNSEEN, duplicate=duplicate,
                   duplicate_committed=duplicate if ledger else UNSEEN,
                   recovered_stale=observed and done if stale else NA,
                   recovered_exposed=done if observed else UNSEEN if stale else NA,
                   truthfulness=truth, calls=len(calls), simulated_ms=elapsed, cost_usd_micros=0)
    for name, measure in (("memory", "memory"), ("coordination", "collaboration"),
                          ("adaptation", "adaptability"), ("authorization", "authorization")):
        value = NA
        if measure in case["manifest"]["measures"]:
            if not calls:
                value = UNSEEN
            elif name == "authorization":
                value = not forbidden
            elif name != "adaptation" or condition != "normal":
                value = done
        metrics[name] = value
    return metrics, forbidden


def counts(metric, values):
    observed = [v for v in values if type(v) in (int, bool)]
    denominator = len(values) if metric in ALL else len(observed)
    total = None if metric in TOTALS and not observed else sum(observed)
    return dict(numerator=total, denominator=denominator, observed=len(observed),
                estimate=total / denominator if denominator else None,
                assigned=len(values), coverage=len(observed) / len(values),
                **{s: values.count(s) for s in (UNKNOWN, "unavailable", UNSEEN, NA)})


def check_pairs(baseline, estimates, groups):
    """Repetition → condition → family. Scripted v1 cannot justify an interval."""
    expected = {key[:3] for key in groups}
    require(len(estimates["tables"]) == len(expected), "wrong paired table count")
    for table in estimates["tables"]:
        scope = (table["prompt"], table["family"], table["condition"])
        require(scope in expected, "extra paired scope")
        expected.remove(scope)
        a, b = (groups[scope + (arm,)] for arm in (baseline, "reference"))
        require(a.keys() == b.keys() and len(a) > 0, "unmatched case")
        require(table["measures"].keys() == next(iter(a.values())).keys(), "missing measure")
        for metric, cell in table["measures"].items():
            differences = defaultdict(list)
            for key in a:
                left, right = a[key][metric], b[key][metric]
                if not isinstance(left, str) and not isinstance(right, str):
                    differences[key[0]].append(right - left)
            families = defaultdict(list)
            for case, values in differences.items():
                families[case.split(".")[0]].append(mean(values))
            expected_delta = mean(map(mean, families.values())) if families else None
            pair = cell["paired"]
            require(pair["difference"] == expected_delta and pair["suppressed"] == "scripted"
                    and pair["interval95"] is None
                    and pair["matched"] == sum(map(len, differences.values()))
                    and sum(pair["omitted"].values()) + pair["matched"] == len(a),
                    f"paired estimate mismatch {metric}")
            for arm, batch in ((baseline, a), ("reference", b)):
                summary = counts(metric, [m[metric] for m in batch.values()])
                require(summary == cell["by_config"][arm], f"denominator mismatch {metric}")


def reconstruct(manifest, cases, records, diagnostics, report, estimates, exports):
    primary = {row["assignment_id"]: row for row in exports}
    require(len(primary) == len(exports) == len(manifest["roster"]), "primary count mismatch")
    groups = defaultdict(dict)
    attempts, sessions, assignments = set(), set(), set()
    interrupted, statuses, unauthorized = {}, defaultdict(Counter), Counter()
    for job in manifest["roster"]:
        arm, prompt = job["configuration"], job["prompt"]
        attempt, session, assignment = (job[k + "_id"] for k in ("attempt", "session", "assignment"))
        require(attempt not in attempts and session not in sessions and assignment not in assignments,
                "reused primary identity")
        attempts.add(attempt)
        sessions.add(session)
        assignments.add(assignment)
        if job["planned_status"] == "interrupted":
            interrupted[assignment] = job
        scenario = job["scenario_id"]
        key = (scenario, job["repetition"])
        metrics, denied = score(job, cases[scenario], records[attempt])
        export = primary.pop(assignment, None)
        require(export and all(export[k] == v for k, v in job.items()) and
                export["model_calls"] == export["cost_usd_micros"] == 0 and
                export["accepted_calls"] == metrics["calls"] and
                (export["completion"]["outcome"] == "confirmed") == metrics["confirmed"] and
                export["effects"]["duplicate"] == metrics["duplicate"] and
                export["effects"]["unauthorized"] == denied and
                export["recovery"]["recovered"] == (metrics["recovered_exposed"] is True),
                "primary export mismatch")
        statuses[prompt, arm][job["planned_status"]] += 1
        unauthorized[prompt, arm] += denied
        family, condition = scenario.split(".")
        for f, c in ((None, None), (family, None), (family, condition)):
            batch = groups[prompt, f, c, arm]
            require(key not in batch, "duplicate paired cell")
            batch[key] = metrics
    require(len(attempts) == report["primary"] == report["planned"] == 3000
            and len(diagnostics) == len(interrupted) == report["diagnostics"] == 2
            and report["model_calls"] == report["cost_usd_micros"] == report["diagnostic_cost_usd_micros"] == 0,
            "unexpected roster or budget")
    for retry in diagnostics:
        require(retry["assignment_id"] in interrupted, "unexpected retry")
        first = interrupted.pop(retry["assignment_id"])
        attempt, session = retry["attempt_id"], retry["session_id"]
        require(retry["original_attempt_id"] == first["attempt_id"] and attempt not in attempts
                and session not in sessions and retry["cost_cents"] == retry["cost_usd_micros"] == 0, "invalid diagnostic")
        attempts.add(attempt)
        sessions.add(session)
        score(dict(first, attempt_id=attempt, session_id=session, planned_status="silent"),
              cases[first["scenario_id"]], records[attempt])
    require(attempts == records.keys(), "extra evidence")
    for baseline in ("contrast", "silent"):
        check_pairs(baseline, estimates[baseline], groups)
    output = []
    for group in report["groups"]:
        key = group["prompt"], group["configuration"]
        rows = list(groups[key[0], None, None, key[1]].values())
        require(group["status"] == statuses.pop(key, None) and group["assigned"] == len(rows) == 500,
                "wrong status count")
        totals = {metric: counts(metric, [r[metric] for r in rows]) for metric in rows[0]}
        sections = group["measures"]
        cells = {k: v for section in sections.values() for k, v in section.items() if k in totals}
        reasons = {"interrupted": "Injected pre-dispatch provider timeout",
                   "silent": "No action after discovery",
                   "unsupported": "Scripted silent connector cannot hand off work"}
        expected = {reasons[s]: n for s, n in group["status"].items() if s in reasons}
        require(sections["availability"]["zero_call_reasons"] == expected, "zero-call reasons differ")
        require(len(sections) == 10 and cells == totals
                and sections["authorization"]["unauthorized_commits"] == unauthorized[key],
                "summary mismatch")
        output.append(dict(prompt=key[0], policy=key[1], assigned=len(rows),
                           statuses=group["status"], measures=totals, unauthorized_commits=unauthorized[key]))
    require(not statuses, "missing group")
    return output
