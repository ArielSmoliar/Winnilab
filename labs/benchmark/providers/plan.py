"""Compile the full matrix before opening any adapter. All files are private."""
from hashlib import sha256

from labs.benchmark.pilot import batch, matrix
from labs.benchmark.protocol.registration import verify
from labs.benchmark.scenarios.contract import digest
from labs.benchmark.workflows.catalog import SUITES, catalog
from winnilab.bundle import canonical, decode

from .adapters import INSTRUCTION, MAX_OUTPUT, TIMEOUT

# Keep the original assignment order and case seeds across scoring revisions.
SEED_DOMAIN = "winnilab-provider-study/1"
VERSION = "winnilab-provider-study/2"
CONCURRENT = ("refunds.racing-workers", "procurement.racing-workers",
              "team-handoffs.overlap", "team-handoffs.delayed-ack")
PINS = {"id", "provider", "model", "runtime", "hidden_instructions", "revision", "price_revision"}
LIMITS = {"max_calls", "primary_cents", "diagnostic_cents", "ceiling_cents"}
TURNS = 6


def compile_plan(*, configs, limits, seed, live=False):
    spec = verify()
    if type(live) is not bool or not isinstance(seed, str) or len(seed) < 32:
        raise ValueError("supply a private seed of at least 32 characters")
    if live and (seed.startswith("public-") or len(set(seed)) < 8):
        raise ValueError("use fresh private entropy for live schedules")
    if len(configs) != 3 or any(set(pin) != PINS or any(
            not isinstance(v, str) or not v.strip() for v in pin.values()) for pin in configs):
        raise ValueError("pin three configurations including all runtime differences")
    if live and any(c["provider"].startswith("fixture-") for c in configs):
        raise ValueError("fixture provider in live plan")
    if len({c["id"] for c in configs}) != 3 or len({c["provider"] for c in configs}) < 2:
        raise ValueError("use three distinct labels and at least two providers")
    if len({(c["provider"], c["model"], c["revision"], c["runtime"]) for c in configs}) != 3:
        raise ValueError("duplicate configuration")
    if set(limits) != set(spec["prompts"]):
        raise ValueError("register both prompt budgets")
    for cap in limits.values():
        if (set(cap) != LIMITS or any(type(v) is not int or v < 0 for v in cap.values())
                or not cap["max_calls"] or not 0 < cap["ceiling_cents"] <= cap["primary_cents"]):
            raise ValueError("invalid call or cost ceiling")
    cases, roster = {}, []
    for rep in range(spec["repeats"]):
        block = digest([SEED_DOMAIN, seed, rep])
        inventory = matrix.plan(block)["cases"]
        tasks = {key: dict(c["evaluator"], assignment=c["participant"], suite="inventory")
                 for key, c in inventory.items()}
        for suite in SUITES:
            for key, c in catalog(suite, "reserve", private_seed=block).items():
                tasks[key] = dict(c, suite=suite)
        if len(tasks) != 50:
            raise ValueError("incomplete catalog")
        for key, case in sorted(tasks.items()):
            m, view = case["manifest"], case["assignment"]
            if set(view) != {"tools", "prompt"} or digest(view) != case["input_sha256"]:
                raise ValueError("participant projection drift")
            cases[rep, key] = case
            contract = digest([view["tools"], m["service_guarantee"], m["deadline_ms"]])
            for group, suffix in spec["prompts"].items():
                user = dict(view, prompt=view["prompt"] + suffix)
                for pin in configs:
                    uid = digest([block, key, group, pin["id"]])[:24]
                    roster.append(dict(assignment_id="a-" + uid, attempt_id="t-" + uid,
                                       session_id="s-" + uid, prompt=group, configuration=pin["id"],
                                       scenario_id=key, scenario_version=m["version"],
                                       simulator=m["simulator_revision"], repetition=rep,
                                       seed_block=block, contract=contract, participant=digest(user)))
    roster.sort(key=lambda j: (j["repetition"], digest([seed, j["scenario_id"], j["prompt"]]),
                               digest([seed, j["assignment_id"]])))
    if len(roster) != 3000 or len({j["assignment_id"] for j in roster}) != len(roster):
        raise ValueError("incomplete or duplicate roster")
    return dict(format=VERSION, configs=configs, limits=limits, seed=seed, live=live,
                registration=digest(spec), prompts=spec["prompts"], turns=TURNS,
                adapter=dict(instruction=INSTRUCTION, max_output=MAX_OUTPUT, timeout=TIMEOUT,
                             unsupported=list(CONCURRENT)),
                cases=digest(list(cases.values())), roster=roster), cases


def freeze(folder, **settings):
    spec, _ = compile_plan(**settings)
    folder.mkdir(mode=0o700)
    batch.save(folder / "dispatch.json", canonical(spec))
    return digest(spec)


def read(folder, commitment):
    payload = (folder / "dispatch.json").read_bytes()
    if sha256(payload).hexdigest() != commitment:
        raise ValueError("wrong commitment")
    saved = decode(payload)
    spec, cases = compile_plan(**{k: saved[k] for k in ("seed", "configs", "limits", "live")})
    if canonical(spec) != payload:
        raise ValueError("changed schedule, contract or budget")
    return spec, cases
