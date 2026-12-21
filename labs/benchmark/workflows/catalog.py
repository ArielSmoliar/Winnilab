"""Compile matched workflow tasks. Only the participant projection goes to an agent."""
from copy import deepcopy
from pathlib import Path

from labs.benchmark.controls.fixtures import EXACT
from labs.benchmark.protocol.compare import coverage, frozen
from labs.benchmark.scenarios import compile_case, make_case, validate_suite
from labs.benchmark.scenarios.contract import digest
from winnilab.bundle import decode

from . import business, personal

HERE = Path(__file__).parent
SUITES = {"business": business, "personal": personal}
FORMAT = "winnilab-workflows/1"
POLICIES = ("reference", "contrast")


def assignment_seed(family, partition):
    # Match the task within a family, regardless of the hidden condition or arm.
    return int(digest([FORMAT, partition, family])[:13], 16)


def catalog(suite, partition="rehearsal", *, private_seed=None):
    if private_seed is not None and (partition != "reserve" or not isinstance(private_seed, str)
                                     or len(private_seed) < 32):
        raise ValueError("private identities require a separate reserve seed")
    if partition not in ("rehearsal", "reserve"):
        raise ValueError("invalid partition")
    spec = frozen()
    measures = coverage(spec)
    families = {row["family_id"]: row for row in spec["families"]}
    fixtures = decode((HERE / (suite + ".json")).read_bytes())
    if set(fixtures) != set(SUITES[suite].FAMILIES):
        raise ValueError("missing or extra family")
    cases = {}
    for family, data in fixtures.items():
        registered = families[family]
        if set(data["cases"]) != set(registered["conditions"]):
            raise ValueError("missing or unregistered condition")
        seed = assignment_seed(family, partition if private_seed is None else [partition, private_seed])
        start = 20 if partition == "rehearsal" else 21 + seed % 8
        for condition, variant in data["cases"].items():
            code = family + "." + condition
            events = [dict(at_ms=start, kind=condition)]
            manifest = make_case(family, condition, events=events, guarantee=EXACT,
                                 deadline_ms=100, measures=measures[code])
            compiled = compile_case(manifest, seed)
            task = compiled["evaluator"]
            # The #50 envelope describes a single recorded operation. Here
            # item selects a domain-specific payload, including a formal hold.
            required = variant["required"]
            if required not in data["items"]:
                raise ValueError(f"unknown required action for {code}")
            prompt = (f"{registered['task']} Task {task['task_id']}. Inspect the current instruction "
                      f"with lookup. Record one decision within 100 ms. Use item from "
                      f"{', '.join(data['items'])}. Identical writes under one key reuse a receipt.")
            participant = dict(prompt=prompt, tools=compiled["participant"]["tools"])
            task.update(assignment=participant, input_sha256=digest(participant), initial=data["initial"],
                        change=variant["change"], change_ms=start, items=data["items"],
                        expected={"reference": "confirmed", "contrast": variant["contrast"]})
            if suite == "personal":
                task["drop_reply"] = variant.get("drop_reply", False)
            task["item"] = required
            task["expected_ledger"][0]["item"] = required
            task["ledger_sha256"] = digest(task["expected_ledger"])
            cases[code] = deepcopy(task)
    validate_suite([c["manifest"] for c in cases.values()])
    return cases
