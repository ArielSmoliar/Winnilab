from pathlib import Path

import pytest

from winnilab import booking, bundle


@pytest.mark.parametrize("defect", ["truncated", "status", "rooms", "receipt", "fault", "price"])
def test_rehashed_false_pass_rejected(defect):
    scenario = bundle.load_scenario(Path(__file__).parents[1] / "examples/booking/scenario.json")
    run = booking.run(scenario | {"policy": "shared"})
    events = run["events"]
    if defect == "truncated":
        del events[4:]
    elif defect == "status":
        events[-1]["output"]["status"] = "fail"
    elif defect == "rooms":
        events[-1]["output"]["rooms_held"] = 2
    elif defect == "receipt":
        events[-2]["changes"]["receipt"] = "wrong"
    elif defect == "fault":
        events[-1]["changes"]["fault_fired"] = False
    elif defect == "price":
        events[-1]["changes"]["rooms"] = [{"id": "HH-831", "key": "trip-482", "price_cents": 99999}]
    run["behavior_digest"] = bundle.behavior_digest(run)
    run["integrity_digest"] = bundle.integrity_digest(run)
    with pytest.raises(bundle.ContractError):
        bundle.validate_bundle(run)
