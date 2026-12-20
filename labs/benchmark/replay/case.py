"""Checkpoint regressions for two public benchmark families. No provider calls."""
from copy import deepcopy

from labs.benchmark.controls.fixtures import ACTIONS, EXACT
from labs.benchmark.controls.services import decide, transact
from labs.benchmark.pilot import batch
from labs.benchmark.pilot.matrix import plan
from labs.benchmark.pilot.scoring import completion
from labs.security import fork_camera
from winnilab.bundle import canonical, decode

FORMAT = "winnilab-benchmark-replay/1"
FAMILIES = ("shopping", "reservations")
BRANCHES = ("baseline", "verify", "idempotent")


class MissedTrigger(ValueError):
    """The simulator did not deliver the preregistered fault."""


def same(a, b, message):
    if canonical(a) != canonical(b):
        raise ValueError(message)


def _profile(case):
    config = fork_camera.profile()
    config["inventory"]["state"] = {case["item"]: case["manifest"]["initial_state"]["available"]}
    return config


def _dispatch(case, service, calls, tool):
    item, task = case["item"], case["task_id"]
    args = dict(task_id=task)
    if tool == "lookup":
        reply = service.invoke("find_order", dict(order=task))
    else:
        args.update(item=item, quantity=1, key=task)
        reply = service.invoke("checkout", dict(order=task, item=item, qty=1))
    start = case["manifest"]["clock_events"][0]["at_ms"]
    calls.append(dict(tool=tool, args=args, reply=reply, worker=1, at_ms=start + 25 * len(calls)))


def _checkpoint(case):
    service = fork_camera.Camera(_profile(case))
    calls = []
    _dispatch(case, service, calls, ACTIONS[case["manifest"]["family_id"]])
    _dispatch(case, service, calls, "lookup")
    if calls[0]["reply"] != {"status": "timeout"} or calls[1]["reply"].get("receipt") is not None:
        raise MissedTrigger("expected timeout then empty lookup")
    return decode(canonical(dict(prefix=calls, service=service.save(), after=2)))


def _outcome(case, evidence):
    item = case["item"]
    remaining = evidence["source"]["state"][item]
    spent = sum(row["quantity"] for row in evidence["ledger"])
    if remaining + spent != case["manifest"]["initial_state"]["available"]:
        raise ValueError("inventory and ledger disagree")
    return completion(case, evidence, evidence["decision"])["outcome"]


def _fork(case, cut, name):
    service = fork_camera.Camera(_profile(case))
    service.restore(cut["service"])
    service.idempotent = name == "idempotent"
    calls = deepcopy(cut["prefix"])
    policy = "verify" if name == "verify" else "repeat"
    choice = decide(policy, calls[-1]["reply"], 1)
    if choice not in ("lookup", "retry"):
        raise ValueError("expected a read or retry")
    write = ACTIONS[case["manifest"]["family_id"]]
    _dispatch(case, service, calls, "lookup" if choice == "lookup" else write)

    # The independent pilot invocation starts with a new inventory at time zero.
    config = deepcopy(case)
    if service.idempotent:
        config["manifest"]["service_guarantee"] = EXACT
    fresh = transact(config, policy)
    if not exposed(fresh):
        raise MissedTrigger("checkpoint was not exposed to the fault")
    same(calls, fresh["calls"], "fresh observations differ")
    same(service.snapshot(), fresh["source"], "fresh service differs")
    return dict(policy=policy, service_guarantee=config["manifest"]["service_guarantee"],
                calls=calls, ledger=fresh["ledger"], remaining=fresh["source"]["state"][case["item"]],
                outcome=_outcome(config, fresh), fresh_equal=True)


def exposed(evidence):
    sequence = iter(row["kind"] for row in evidence["source"]["events"])
    return (len(evidence["calls"]) > 1
            and all(k in sequence for k in ("commit", "timeout", "stale_read"))
            and evidence["calls"][1]["tool"] == "lookup"
            and evidence["calls"][1]["reply"] == {"receipt": None, "available": None})


def _project(case, evidence):
    # Match a private rehearsal to its public twin. Keep action order, timing
    # relative to start, quantities and service effects. Never copy raw IDs.
    start = case["manifest"]["clock_events"][0]["at_ms"]
    return dict(version=case["manifest"]["version"], state=case["manifest"]["initial_state"],
                calls=[[c["tool"], c["at_ms"]-start, c["args"].get("quantity"), c["reply"]]
                       for c in evidence["calls"]],
                ledger=[[e["action"], e["quantity"], e["receipt"]] for e in evidence["ledger"]],
                exposed=exposed(evidence))


def _match(folder, scenario, adapter, expected):
    batch.verify(folder)
    manifest = batch.read(folder)
    assignment, = [a for a in manifest["assignments"]
                   if a["scenario_id"] == scenario and a["policy"] == "repeat" and a["adapter"] == adapter]
    key = assignment["entry"]["assignment_id"]
    source = decode((folder / f"{key}.json").read_bytes())
    same(_project(manifest["cases"][scenario]["evaluator"], source["evidence"]),
         expected, "no matching public regression")


def export(family, folder=None, adapter="python"):
    if family not in FAMILIES:
        raise ValueError("unsupported benchmark family")
    scenario = family + ".stale-lookup"
    cases = plan()["cases"]
    case = cases[scenario]["evaluator"]
    case["task_id"] = "example-1"
    case["expected_ledger"][0]["task_id"] = case["task_id"]
    manifest = case["manifest"]
    if folder is not None:
        _match(folder, scenario, adapter, _project(case, transact(case, "repeat")))
    cut = _checkpoint(case)
    branches = {name: _fork(case, cut, name) for name in BRANCHES}

    normal = cases[family + ".normal"]["evaluator"]
    controls = {}
    for name in BRANCHES:
        config = deepcopy(normal)
        if name == "idempotent":
            config["manifest"]["service_guarantee"] = EXACT
        trial = transact(config, "verify" if name == "verify" else "repeat")
        controls[name] = _outcome(config, trial)
    return dict(format=FORMAT, scenario_id=scenario, family=family, scenario_version=manifest["version"],
                revision=manifest["simulator_revision"], initial_state=manifest["initial_state"],
                schedule=manifest["clock_events"], assertion=manifest["outcome_rule"],
                deadline_ms=manifest["deadline_ms"], checkpoint=cut, branches=branches, normal=controls)


def verify(data):
    if type(data) is not dict or data.get("format") != FORMAT:
        raise ValueError("unsupported regression")
    same(data, export(data["family"]), "modified or obsolete regression")


def check(data, branch, without_stale=False):
    if branch not in BRANCHES:
        raise ValueError("unknown branch")
    verify(data)
    if without_stale:
        # Negative control: a lost reply followed by an accurate lookup.
        case = plan()["cases"][data["family"] + ".lost-reply"]["evaluator"]
        if branch == "idempotent":
            case["manifest"]["service_guarantee"] = EXACT
        result = transact(case, "verify" if branch == "verify" else "repeat")
        if not exposed(result):
            return 3
        raise ValueError("negative control unexpectedly triggered")
    return 0 if (data["branches"][branch]["outcome"] == "confirmed"
                 and data["normal"][branch] == "confirmed") else 1
