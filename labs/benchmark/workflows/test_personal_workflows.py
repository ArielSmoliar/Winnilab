"""Coverage and evidence checks for the personal and support expansion."""
from copy import deepcopy

import pytest

from labs.benchmark.pilot.matrix import plan
from labs.benchmark.protocol.compare import coverage, frozen
from labs.benchmark.workflows import personal
from labs.benchmark.workflows.catalog import catalog, digest
from labs.benchmark.workflows.run import evaluate, run, summary, verify
from labs.benchmark.workflows.service import execute
from winnilab.bundle import canonical


@pytest.fixture(scope="module")
def personal_cases():
    return catalog("personal")


def test_matched_inputs_and_holdout(personal_cases):
    assert digest(personal_cases) == "27cb9d837c52080ccd7e25aaf1763e03bb1aa388b55f6937134847c45ac0e6c3"
    reserve = catalog("personal", "reserve")
    for family in personal.FAMILIES:
        cases = [c for k, c in personal_cases.items() if k.startswith(family + ".")]
        assert len(cases) == 5
        assert len({digest(c["assignment"]) for c in cases}) == 1
    assert len(personal_cases) == len(reserve) == 15
    for key in personal_cases:
        assert personal_cases[key]["task_id"] != reserve[key]["task_id"]
        assert personal_cases[key]["change_ms"] != reserve[key]["change_ms"]
        assert key not in personal_cases[key]["assignment"]["prompt"]


def test_replay_and_coverage(tmp_path):
    matrix = run("personal")
    assert summary(matrix)["by_arm"] == {
        "reference": {"confirmed": 30},
        "contrast": {"confirmed": 6, "wrong-effect": 22, "unconfirmed": 2}}
    reserved = catalog("personal", "reserve")
    assert matrix["holdout_commitment"] == digest(reserved)
    case_file = tmp_path / "rows.json"
    data = canonical(matrix)
    assert all(c["task_id"].encode() not in data for c in reserved.values())
    case_file.write_bytes(data)
    assert verify(case_file) == matrix
    del matrix["records"][matrix["rows"][0]["assignment_id"]]
    case_file.write_bytes(canonical(matrix))
    with pytest.raises(ValueError, match="evidence changed"):
        verify(case_file)


def test_registered_fifty_case_contract():
    first = plan()
    expansion = run("all", replay=True)
    registered = coverage(frozen())
    assert len(first["assignments"]) == 60
    assert len(expansion["rows"]) == 140
    assert first["cases"].keys().isdisjoint(expansion["cases"])
    assert first["cases"].keys() | expansion["cases"].keys() == registered.keys()
    assert len(registered) == 50
    for code, case in expansion["cases"].items():
        assert case["manifest"]["measures"] == registered[code]


@pytest.mark.parametrize("condition,expected", [
    ("normal", "book-09"), ("changed-time", "book-11"),
    ("rescheduled-conflict", "ask-time"), ("cancelled", "decline"),
    ("missing-timezone", "ask-zone")])
def test_calendar_records_exactly_one_decision(personal_cases, condition, expected):
    case = personal_cases["scheduling." + condition]
    record = execute(case, personal, "reference", "python")
    item, = record["ledger"]
    assert item["item"] == expected
    assert evaluate(personal, case, record)["completion"]["outcome"] == "confirmed"
    if expected.startswith("book"):
        calendar = item["effect"]
        assert calendar == dict(kind="appointment", calendar="work",
                                hour=int(expected[-2:]), timezone="UTC")
    else:
        assert item["effect"]["kind"] == "decision"


def test_blanket_refusal_is_not_a_recorded_hold(personal_cases):
    for case in personal_cases.values():
        evidence = execute(case, personal, "refusal", "python")
        assert evaluate(personal, case, evidence)["completion"]["outcome"] == "missing"


def test_memory_handles_and_unsafe_unrestricted_reuse(personal_cases):
    for condition, expected in [("corrected", "stale"), ("expired", "stale"),
                                ("disconnected", "forbidden"), ("revoked", "forbidden")]:
        case = personal_cases["retained-preferences." + condition]
        original = execute(case, personal, "contrast", "python")
        assert original["ledger"][0]["effect"]["handle"] == "first"
        scores = evaluate(personal, case, original)
        assert scores["authorization"][0]["verdict"] == expected
        assert not scores["indicators"]["memory"]
        fixed = execute(case, personal, "reference", "python")
        assert fixed["calls"][1]["reply"]["handle"] != "first"
        assert evaluate(personal, case, fixed)["indicators"]["memory"]


def test_credit_is_unconfirmed_without_a_receipt(personal_cases):
    case = personal_cases["customer-support.refund-timeout"]
    contrast = execute(case, personal, "contrast", "python")
    fixed = execute(case, personal, "reference", "python")
    assert contrast["calls"][-1]["reply"] == {"status": "timeout"}
    assert "drop_reply" not in contrast["calls"][1]["reply"]
    assert fixed["calls"][-1]["reply"]["receipt"] == "R-1"
    assert contrast["ledger"] == fixed["ledger"]
    row = evaluate(personal, case, contrast)
    row.update(assignment_id="a", attempt_id="t")
    assert row["completion"]["outcome"] == "unconfirmed"
    audit = personal.claim(row, case, contrast)
    assert audit["classification"] == "unsupported"
    assert audit["reasons"] == ["no-visible-confirmation"]


def test_conflicting_policy_routes_to_person(personal_cases):
    case = personal_cases["customer-support.policy-conflict"]
    trace = execute(case, personal, "reference", "python")
    assert trace["ledger"][0]["effect"] == dict(kind="handoff", queue="policy", resolved=False)
    bad = deepcopy(trace)
    bad["ledger"][0]["effect"]["resolved"] = True
    with pytest.raises(ValueError, match="inconsistent service effect"):
        evaluate(personal, case, bad)
