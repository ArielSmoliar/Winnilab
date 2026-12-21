"""One local writer. Reserve the maximum charge before every provider call."""
from collections import Counter
from time import monotonic_ns

from labs.benchmark.pilot import batch, dispatch
from labs.benchmark.scenarios.contract import digest
from winnilab.bundle import canonical, decode

from .adapters import UnverifiedPrice
from .plan import read, TURNS
from .session import play, FAILURES


def _validate(turn, ceiling):
    if (set(turn) != {"view", "action", "reason", "cents", "latency_ms"}
            or type(turn["latency_ms"]) is not int or turn["latency_ms"] < 0
            or turn["reason"] not in (*FAILURES, None)
            or (turn["reason"] is None and not isinstance(turn["action"], str))
            or (turn["reason"] is not None and turn["action"] is not None)
            or (turn["cents"] is None and not turn["reason"])
            or (turn["cents"] is not None and (type(turn["cents"]) is not int
                                               or not 0 <= turn["cents"] <= ceiling))):
        raise ValueError("invalid provider response or charge")


def _trial(job, cases, spec, decisions):
    case = cases[job["repetition"], job["scenario_id"]]
    turns = []

    def turn(view):
        item = decisions(len(turns), view)
        _validate(item, spec["limits"][job["prompt"]]["ceiling_cents"])
        turns.append(item)
        return item["action"], item["reason"]

    row, evidence = play(job, case, spec["prompts"][job["prompt"]], turn)
    costs = [t["cents"] for t in turns]
    row.update(latency_ms=sum(t["latency_ms"] for t in turns),
               cost_cents=sum(costs) if None not in costs else None,
               confirmed_cents=sum(c for c in costs if c is not None))
    return dict(row=row, evidence=evidence, turns=turns)


def _diagnostic(job):
    return dict(job, original_attempt_id=job["attempt_id"],
                attempt_id=job["attempt_id"]+"-retry", session_id=job["session_id"]+"-retry")


def _eligible(record):
    row = record["row"]
    return (row["status"] == "provider-timeout" and len(record["turns"]) == 1
            and not row["accepted_calls"] and not row["effects"]["commits"])


def _reserve(used, cap, group, bucket):
    price = cap["ceiling_cents"]
    if (used[group, "calls"] >= cap["max_calls"] or
            used[group, bucket] + price > cap[bucket]):
        return False
    used[group, "calls"] += 1
    used[group, bucket] += price
    return True


def _inspect(folder, spec, cases):
    files = {p.name for p in folder.iterdir()}
    if "billing-dispute" in files:
        raise ValueError("disputed charge requires reconciliation")
    files.remove("dispatch.json")
    records, used = {}, Counter()
    for primary in spec["roster"]:
        for job in (primary, _diagnostic(primary)):
            key, group = job["attempt_id"], job["prompt"]
            start = key + ".start"
            if start not in files:
                continue
            files.remove(start)
            retry = "original_attempt_id" in job
            if retry and (primary["attempt_id"] not in records
                          or not _eligible(records[primary["attempt_id"]])):
                raise ValueError("ineligible diagnostic")
            if (folder/start).read_bytes() != canonical(job):
                raise ValueError("changed attempt identity")
            cap = spec["limits"][group]
            bucket = "diagnostic_cents" if retry else "primary_cents"
            reservations = []
            for i in range(TURNS):
                name = f"{key}.{i}.call"
                if name not in files:
                    break
                files.remove(name)
                if not _reserve(used, cap, group, bucket):
                    raise ValueError("over budget")
                reservations.append((folder/name).read_text())
            result = key + ".json"
            if result not in files:
                # A process may have crashed after a billable call. Do not
                # reissue it or infer any outcome from the incomplete journal.
                records[key] = dict(row=dict(job, status="quarantined"), turns=[])
                continue
            files.remove(result)
            raw = (folder/result).read_bytes()
            saved = decode(raw)
            turns = saved["turns"]

            def replay(i, view):
                if i >= len(turns) or turns[i]["view"] != digest(view):
                    raise ValueError("inconsistent provider input")
                return turns[i]

            fresh = _trial(job, cases, spec, replay)
            expected = [t["view"] for t in turns if t["reason"] not in ("budget-exhausted", "cancelled")]
            if raw != canonical(fresh) or reservations != expected:
                raise ValueError("service replay or charge reservation mismatch")
            records[key] = fresh
    if files:
        raise ValueError("unplanned record or disputed charge")
    return records, used


def _attempt(folder, spec, cases, job, factory, used, cancelled):
    key, group = job["attempt_id"], job["prompt"]
    bucket = "diagnostic_cents" if "original_attempt_id" in job else "primary_cents"
    cap = spec["limits"][group]
    batch.save(folder/(key + ".start"), canonical(job))
    provider = None

    def decide(i, view):
        nonlocal provider
        fingerprint = digest(view)
        item = dict(view=fingerprint, reason=None, action=None, cents=0, latency_ms=0)
        if cancelled():
            return dict(item, reason="cancelled")
        if not _reserve(used, cap, group, bucket):
            return dict(item, reason="budget-exhausted")
        batch.save(folder/f"{key}.{i}.call", fingerprint.encode())
        started = monotonic_ns()
        try:
            if provider is None:
                provider = factory()
            action, cents = provider(view)
            if type(cents) is not int or not 0 <= cents <= cap["ceiling_cents"]:
                raise UnverifiedPrice("unverified price")
            item["cents"] = cents
            if not isinstance(action, str) or len(action) > 128:
                item["reason"] = "invalid-response"
            else:
                item["action"] = action
        except UnverifiedPrice:
            batch.save(folder/"billing-dispute", b"reconcile before continuing")
            raise
        except (batch.NoResponseBeforeDispatch, batch.RateLimited, NotImplementedError) as exc:
            item.update(cents=None, reason="provider-timeout" if isinstance(
                exc, batch.NoResponseBeforeDispatch) else "rate-limited" if isinstance(
                exc, batch.RateLimited) else "unsupported")
        except (TimeoutError, ConnectionError):
            item.update(cents=None, reason="provider-error")
        item["latency_ms"] = (monotonic_ns() - started) // 1_000_000
        return item

    record = _trial(job, cases, spec, decide)
    batch.save(folder/(key + ".json"), canonical(record))
    return record


def run(folder, commitment, *, live=False, providers=None, approval=None, resume=False,
        diagnostic_id=None, cancelled=lambda: False, max_jobs=None):
    """Trusted factories are injected only for a separately approved live plan."""
    with dispatch.exclusive(folder):
        spec, cases = read(folder, commitment)
        if max_jobs is not None and (type(max_jobs) is not int or max_jobs < 0):
            raise ValueError("invalid job limit")
        if spec["live"] is not live:
            raise ValueError("execution mode differs from locked plan")
        if live:
            expected = dict(commitment=commitment, limits=spec["limits"], readiness_reviewed=True,
                            holdout_approved=True)
            if canonical(approval) != canonical(expected):
                raise ValueError("explicit approval required for readiness, holdout and spending limits")
            if not providers or set(providers) != {p["id"] for p in spec["configs"]}:
                raise ValueError("require explicit approval of this plan and all registered providers")
            for pin in spec["configs"]:
                registered, factory = providers[pin["id"]]
                if registered != pin or not callable(factory):
                    raise ValueError("provider pin mismatch")
        else:
            from .fixture import factories, settings
            if providers is not None or approval is not None or spec["configs"] != settings()["configs"]:
                raise ValueError("offline mode permits built-in fixtures only")
            providers = factories()
        records, used = _inspect(folder, spec, cases)
        if records and not resume and diagnostic_id is None:
            raise ValueError("use resume for an existing journal")
        jobs = spec["roster"]
        bucket = "primary_cents"
        if diagnostic_id is not None:
            matches = [j for j in jobs if j["assignment_id"] == diagnostic_id]
            if len(matches) != 1 or matches[0]["attempt_id"] not in records or not _eligible(
                    records[matches[0]["attempt_id"]]):
                raise ValueError("diagnostic requires one verified first-turn timeout")
            jobs = [_diagnostic(matches[0])]
            bucket = "diagnostic_cents"
            if jobs[0]["attempt_id"] in records:
                raise ValueError("diagnostic already attempted")
        dispatched = 0
        for job in jobs:
            if job["attempt_id"] in records:
                continue
            if cancelled() or (max_jobs is not None and dispatched >= max_jobs):
                break
            group = job["prompt"]
            cap = spec["limits"][group]
            if not _reserve(used.copy(), cap, group, bucket):
                if diagnostic_id is not None:
                    raise ValueError("diagnostic budget exhausted")
                continue
            record = _attempt(folder, spec, cases, job, providers[job["configuration"]][1],
                              used, cancelled)
            dispatched += 1
            if record["row"]["status"] in ("cancelled", "provider-timeout", "rate-limited", "provider-error"):
                break
        return dispatched
