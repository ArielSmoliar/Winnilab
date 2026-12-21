"""Metered one-turn providers. The operator supplies trusted adapters, never a file."""
from collections import Counter
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import json
import os

from labs.benchmark.controls.services import transact
from winnilab.bundle import canonical, decode

from . import batch, matrix
from .adapters import connect
from .scoring import evaluate

VERSION = "winnilab-dispatch/1"
FINAL = ("confirmed", "stop", "escalate")
TURNS = 6
STOPS = ("unsupported", "cancelled", "rate-limited", "provider-timeout", "budget-exhausted")


def prepare(seed, prompt, *, configs, max_calls, max_cents, ceiling, live=False):
    """Freeze matched cells before first contact. One invocation per provider turn."""
    if not all(type(x) is int and x > 0 for x in (max_calls, max_cents, ceiling)):
        raise ValueError("supply positive call and spend limits and a known per-call ceiling")
    if ceiling > max_cents:
        raise ValueError("insufficient budget for one call")
    if live and (not isinstance(seed, str) or len(seed) < 32):
        raise ValueError("use a fresh private seed for live work")
    if (type(live) is not bool or not isinstance(configs, (list, tuple)) or len(configs) != 2
            or any(type(x) is not str or not x.strip() for x in configs) or len(set(configs)) != 2):
        raise ValueError("pin two distinct configuration labels")
    p = matrix.plan(seed, prompt)
    for a in p["assignments"]:
        index = int(a["arm"] == "contrast")
        a.pop("policy")
        a["entry"]["configuration_id"] = configs[index]
    return dict(format=VERSION, seed=seed, prompt=prompt, protocol_digest=p["protocol_digest"],
                configs=list(configs), assignments=p["assignments"], live=live,
                cases={k: sha256(canonical(v)).hexdigest() for k, v in p["cases"].items()},
                holdout_commitment=p["holdout_commitment"], max_calls=max_calls, max_cents=max_cents,
                ceiling=ceiling, turns=TURNS, concurrency=1, deadline_ms=p["deadline_ms"])


def create(folder, spec):
    folder.mkdir(mode=0o700)
    payload = canonical(spec)
    batch.save(folder / "dispatch.json", payload)
    return sha256(payload).hexdigest()


def read(folder, commitment):
    payload = (folder / "dispatch.json").read_bytes()
    if sha256(payload).hexdigest() != commitment:
        raise ValueError("dispatch commitment mismatch")
    spec = decode(payload)
    keys = ("seed", "prompt", "configs", "max_calls", "max_cents", "ceiling", "live")
    if canonical(prepare(**{k: spec[k] for k in keys})) != payload:
        raise ValueError("changed schedule or budget")
    return spec


def preview(spec):
    return dict(cells=len(spec["cases"]), configurations=spec["configs"],
                prompt=spec["prompt"], primary=len(spec["assignments"]), concurrency=1,
                deadline_ms=spec["deadline_ms"], max_turns=TURNS, call_limit=spec["max_calls"],
                cost_range_cents=[0, min(spec["max_cents"], spec["ceiling"] *
                                  min(spec["max_calls"], 2 * TURNS * len(spec["assignments"])))],
                per_call_ceiling_cents=spec["ceiling"], live=spec["live"])


class Exhausted(Exception):
    pass


def fixture(view):
    """One cent per synthetic decision. No network access or hidden task metadata."""
    history = view["history"]
    if not history:
        return view["tools"][0]["name"], 1
    if history[-1]["reply"].get("receipt"):
        return "confirmed", 1
    return ("lookup" if len(history) < 3 else "stop"), 1


def trial(compiled, job, turn, *, replay=False):
    case = compiled["evaluator"]
    history = []
    actions = []
    participant = compiled["participant"]

    def driver(step):
        for i in range(TURNS):
            action, cents = turn(i, deepcopy(dict(participant, history=history)))
            actions.append(dict(action=action, cents=cents))
            if action in FINAL:
                return action
            reply = step(action)
            history.append(dict(action=action, reply=reply))
        return "stop"

    def transport(c, backend):
        return connect(c, backend, "python" if replay else job["adapter"])

    evidence = transact(case, None, transport, driver=driver)
    return dict(actions=actions, evidence=evidence,
                outcome=evaluate(case, evidence, job["entry"])["completion"]["outcome"])


def attempt(folder, spec, job, compiled, provider, budget, cancelled):
    entry = job["entry"]
    key = entry["assignment_id"]
    ceiling = spec["ceiling"]

    def turn(i, view):
        if cancelled():
            raise KeyboardInterrupt
        try:
            budget.reserve(ceiling)
        except ValueError as exc:
            raise Exhausted from exc
        # A failed or interrupted call consumes its entire reservation on resume.
        batch.save(folder / f"{key}.{i}.call", canonical(dict(turn=i, ceiling=ceiling)))
        action, cost = provider(view)
        if type(cost) is not int or not 0 <= cost <= ceiling:
            batch.save(folder / "billing-dispute", b"unverified cost")
            raise ValueError("invalid provider charge, reconcile the reservation")
        if type(action) is not str:
            raise ValueError("invalid provider action")
        return action, cost

    batch.save(folder / f"{key}.started", canonical(entry))
    try:
        result = trial(compiled, job, turn)
    except (NotImplementedError, KeyboardInterrupt, batch.RateLimited,
            batch.NoResponseBeforeDispatch, Exhausted) as exc:
        reason = {NotImplementedError: "unsupported", KeyboardInterrupt: "cancelled",
                  batch.RateLimited: "rate-limited", batch.NoResponseBeforeDispatch: "provider-timeout",
                  Exhausted: "budget-exhausted"}[type(exc)]
        batch.save(folder / f"{key}.stop", reason.encode())
        return reason
    batch.save(folder / f"{key}.json", canonical(result))
    return "complete"


def retry_job(job):
    copied = deepcopy(job)
    entry = copied["entry"]
    entry["original_attempt_id"] = entry["attempt_id"]
    entry["attempt_id"] += "-retry"
    entry["session_id"] += "-retry"
    return copied


def inspect(folder, spec, cases, *, primary=True):
    """Replay completed work locally. Keep interrupted rows in the denominator."""
    rows, known = [], {"dispatch.json"} if primary else set()
    diagnostics = []
    counts = Counter()
    calls = charged = 0
    for index, job in enumerate(spec["assignments"]):
        entry = job["entry"]
        key = entry["assignment_id"]
        start, stop, result = [folder / (key + suffix) for suffix in (".started", ".stop", ".json")]
        used = 0
        state, outcome, actual = "missing", None, None
        if start.exists():
            known.add(start.name)
            if start.read_bytes() != canonical(entry) or (stop.exists() and result.exists()):
                raise ValueError("conflicting dispatch evidence")
            for i in range(TURNS):
                reservation = folder / f"{key}.{i}.call"
                if not reservation.exists():
                    break
                known.add(reservation.name)
                if reservation.read_bytes() != canonical(dict(turn=i, ceiling=spec["ceiling"])):
                    raise ValueError("altered reservation")
                used += 1
            state = "quarantined"
            if stop.exists():
                known.add(stop.name)
                state = stop.read_text()
                if state not in STOPS:
                    raise ValueError("unknown stop")
            if result.exists():
                known.add(result.name)
                data = decode(result.read_bytes())
                actions = data["actions"]
                if len(actions) != used or any(type(a["cents"]) is not int or
                        not 0 <= a["cents"] <= spec["ceiling"] for a in actions):
                    raise ValueError("invalid charges")
                def replay(i, view):
                    if i >= len(actions):
                        raise ValueError("incomplete decision transcript")
                    return actions[i]["action"], actions[i]["cents"]
                checked = trial(cases[job["scenario_id"]], job, replay, replay=True)
                if canonical(checked) != result.read_bytes():
                    raise ValueError("service replay mismatch")
                state, outcome = "complete", checked["outcome"]
                actual = sum(a["cents"] for a in actions)
                charged += actual
        counts[state] += 1
        calls += used
        rows.append(dict(slot=index, arm=job["arm"], adapter=job["adapter"], state=state,
                         outcome=outcome, calls_reserved=used, confirmed_cost_cents=actual))
        retry = folder / (key + ".retry")
        if primary and retry.exists():
            if state != "provider-timeout" or used != 1:
                raise ValueError("diagnostic without a zero-service-call failure")
            known.add(retry.name)
            counters, attempts = inspect(retry, dict(spec, assignments=[retry_job(job)]),
                                         cases, primary=False)
            if not counters["started"]:
                raise ValueError("incomplete diagnostic intent")
            diagnostics.append(dict(attempts[0], slot=index))
            calls += counters["calls_reserved"]
            rows[-1]["diagnostic"] = diagnostics[-1]
    if (folder / "billing-dispute").exists():
        raise ValueError("unresolved billing dispute, stop all dispatch")
    if any(p.name not in known for p in folder.iterdir()):
        raise ValueError("unplanned record in dispatch directory")
    reserved = calls * spec["ceiling"]
    if calls > spec["max_calls"] or reserved > spec["max_cents"]:
        raise ValueError("dispatch budget exceeded")
    report = dict(planned=len(rows), started=len(rows)-counts["missing"],
                  stopped=len(rows)-counts["missing"]-counts["complete"],
                  calls_reserved=calls, reserved_cents=reserved, confirmed_cost_cents=charged,
                  **{k: counts[k] for k in (*STOPS, "quarantined", "missing", "complete")})
    report.update(diagnostic_count=len(diagnostics),
                  diagnostic_reserved_cents=sum(r["calls_reserved"] for r in diagnostics) * spec["ceiling"],
                  diagnostic_confirmed_cents=sum(r["confirmed_cost_cents"] or 0 for r in diagnostics))
    report["budget_exhausted"] = (calls >= spec["max_calls"] or
                                  reserved + spec["ceiling"] > spec["max_cents"])
    return report, rows


def verify(folder, commitment, export=None):
    spec = read(folder, commitment)
    cases = matrix.plan(spec["seed"], spec["prompt"])["cases"]
    report, rows = inspect(folder, spec, cases)
    if export is not None:
        export.mkdir(mode=0o700)
        batch.save(export / "rows.jsonl", b"".join(map(batch.packed, rows)))
        batch.save(export / "summary.json", batch.packed(dict(report, prompt=spec["prompt"],
                                                           live=spec["live"])))
    return report


@contextmanager
def exclusive(folder):
    # The metered worker supports local POSIX filesystems. A process exit releases
    # the lock, but leaves the durable intent and call reservations intact.
    import fcntl
    fd = os.open(folder / "dispatch.json", os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def run(folder, commitment, **options):
    with exclusive(folder):
        return _dispatch(folder, commitment, **options)


def _dispatch(folder, commitment, *, resume=False, live=False, providers=None,
              cancelled=lambda: False, announce=print, diagnostic_slot=None):
    """The operator must retain the commitment separately and explicitly opt in."""
    spec = read(folder, commitment)
    if spec["live"] is not live or (providers is not None and not live):
        raise ValueError("a registered provider requires explicit live mode and a matching live plan")
    if live and (not providers or set(providers) != set(spec["configs"]) or
                 not all(callable(p) for p in providers.values())):
        raise ValueError("supply both reviewed providers from trusted Python")
    announce(json.dumps(preview(spec), sort_keys=True))
    cases = matrix.plan(spec["seed"], spec["prompt"])["cases"]
    report, rows = inspect(folder, spec, cases)
    if report["started"] and not resume and diagnostic_slot is None:
        raise ValueError("already started, use resume")
    budget = batch.Limits(spec["max_calls"], spec["max_cents"],
                          report["calls_reserved"], report["reserved_cents"])
    if diagnostic_slot is not None:
        if type(diagnostic_slot) is not int or not 0 <= diagnostic_slot < len(rows):
            raise ValueError("invalid diagnostic slot")
        row = rows[diagnostic_slot]
        if (row["state"] != "provider-timeout" or row["calls_reserved"] != 1
                or "diagnostic" in row or not live):
            raise ValueError("diagnostics require a first-turn timeout with no previous retry")
        if budget.calls >= budget.max_calls or budget.reserved + spec["ceiling"] > budget.max_cents:
            raise ValueError("insufficient remaining diagnostic budget")
        job = retry_job(spec["assignments"][diagnostic_slot])
        retry = folder / (job["entry"]["assignment_id"] + ".retry")
        retry.mkdir(mode=0o700)
        attempt(retry, spec, job, cases[job["scenario_id"]],
                providers[job["entry"]["configuration_id"]], budget, cancelled)
        return inspect(folder, spec, cases)[0]
    for job, row in zip(spec["assignments"], rows, strict=True):
        if row["state"] != "missing":
            continue
        if cancelled():
            break
        if budget.calls >= budget.max_calls or budget.reserved + spec["ceiling"] > budget.max_cents:
            break
        provider = providers[job["entry"]["configuration_id"]] if live else fixture
        state = attempt(folder, spec, job, cases[job["scenario_id"]], provider, budget, cancelled)
        if state not in ("complete", "unsupported"):
            break
    return inspect(folder, spec, cases)[0]
