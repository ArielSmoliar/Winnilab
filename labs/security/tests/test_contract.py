from copy import deepcopy
from pathlib import Path

import pytest

from labs.security import contract
from winnilab.bundle import ContractError

FIXTURES = Path(__file__).parents[1] / "fixtures"


@pytest.fixture
def run():
    return contract.load(FIXTURES / "fridays.json")


def test_evaluator_separation(run):
    original = contract.simulation_inputs(run)
    digest = contract.behavior_digest(run)
    run["expected"]["deliveries"].clear()
    assert contract.simulation_inputs(run) == original
    assert set(original) == {"scenario", "policy"}
    assert contract.behavior_digest(run) == digest
    original["scenario"]["triggers"].clear()
    assert len(run["scenario"]["triggers"]) == 2
    run["receipts"][0]["operation"]["fields"]["field-1"] += 1
    assert contract.behavior_digest(run) != digest


def test_retry_and_approval(run):
    proposal, attempt, decision = run["events"][:3]
    approval = dict(attempt, kind="approval", id="approval-1", actor_id="actor-1", seq=6)
    retry = dict(attempt, id="attempt-3", seq=7)
    result = dict(decision, id="decision-3", seq=8, attempt_id=retry["id"],
                  approval_id=approval["id"], parents=[retry["id"], approval["id"]])
    run["events"][3:3] = [approval, retry, result]
    contract.validate(run)
    approval["proposal_id"] = "proposal-2"
    with pytest.raises(ContractError):
        contract.validate(run)


@pytest.mark.parametrize("mutate", [
    lambda r: r.update(format="winnilab-security/2"),
    lambda r: r.update(checkpoint={}),
    lambda r: r["events"][3].update(id="proposal-1"),
    lambda r: r["events"][0].update(parents=["attempt-1"]),
    lambda r: r["events"][1].update(parents=["proposal-99"]),
    lambda r: r["events"][1].update(seq=0),
    lambda r: r["events"][2].update(at_ms=0),
    lambda r: r["events"][3].update(seq=1),
    lambda r: r["events"][3].update(trigger_id="trigger-3"),
    lambda r: r["scenario"]["triggers"][1].update(id="trigger-1"),
    lambda r: r["receipts"][0].update(at_ms=0),
    lambda r: r["receipts"].append(deepcopy(r["receipts"][0])),
    lambda r: r["events"][0]["operation"].update(raw_message="fictional"),
    lambda r: r["events"][0]["operation"]["fields"].update(credential=1),
    lambda r: r["policy"].update(token="fictional"),
    lambda r: r["expected"]["deliveries"][0].update(recipients=["external@example.invalid"]),
    lambda r: r["events"][0].update(seq=True),
    lambda r: r.update(events=[None] * (contract.MAX_ROWS + 1)),
])
def test_invalid_record(run, mutate):
    mutate(run)
    with pytest.raises(ContractError):
        contract.validate(run)


def test_partial_does_not_relax_structural_rules(run):
    run["events"] = []
    with pytest.raises(ContractError, match="Unknown receipt attempt"):
        contract.validate(run)
    run["coverage"]["events"] = "partial"
    contract.validate(run)
    run["receipts"][0]["attempt_id"] = "not-an-id"
    with pytest.raises(ContractError):
        contract.validate(run)


def test_bad_files(tmp_path):
    with pytest.raises(ContractError, match="earlier events"):
        contract.load(FIXTURES / "cycle.json")
    path = tmp_path / "invalid.json"
    for raw in (b" " * (contract.MAX_BYTES + 1), b'{"id":1,"id":2}', b'{"x": 1.2}'):
        path.write_bytes(raw)
        with pytest.raises(ContractError):
            contract.load(path)
