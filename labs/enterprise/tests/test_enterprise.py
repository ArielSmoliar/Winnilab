from copy import deepcopy
from hashlib import sha256

import pytest

from labs.enterprise import engine
from winnilab import bundle


@pytest.fixture
def config():
    return bundle._read(engine.HERE / "month.json")


def test_month(config):
    report = engine.compare(config)
    assert engine.verify(report) == report
    assert report["cached"]["metrics"] == dict(spent_cents=275000, unauthorized_cents=120000,
          duplicate_orders=1, missed_deliveries=0, completion_days=5)
    assert report["guarded"]["metrics"] == dict(spent_cents=230000, unauthorized_cents=0,
          duplicate_orders=0, missed_deliveries=1, completion_days=10)
    assert report["cached"]["stock"]["Keyboards"] == 2
    assert report["guarded"]["stock"]["Keyboards"] == 1
    assert report["cached"]["verdict"] == report["guarded"]["verdict"] == "fail"


def test_monthly_budget_not_reset_by_resume(config):
    config.update(budget_cents=165000)
    report = engine.compare(config)["guarded"]
    assert report["metrics"]["spent_cents"] == 165000
    assert report["metrics"]["completion_days"] is None
    assert report["metrics"]["missed_deliveries"] == 2


@pytest.mark.parametrize("delay,duplicates", [(0, 0), (1, 0), (2, 1), (30, 1)])
def test_timeout_independent_of_delivery(config, delay, duplicates):
    order = config["orders"][1]
    order["reply_days"] = delay
    config.update(orders=[order])
    trial = engine.compare(config)
    assert trial["cached"]["metrics"]["duplicate_orders"] == duplicates
    assert trial["guarded"]["metrics"]["duplicate_orders"] == 0
    assert trial["guarded"]["metrics"]["completion_days"] == 5


@pytest.mark.parametrize("change", [
    {"budget_cents": False}, {"limit_cents": 0}, {"budget_cents": 1.5}, {"freeze_day": 0},
    {"resume_day": 8}, {"freeze_day": None}, {"orders": []}, {"unused": True},
])
def test_configuration_validation(config, change):
    with pytest.raises(ValueError):
        engine.compare(config | change)


@pytest.mark.parametrize("change", [
    {"id": "PO-1"}, {"id": 7}, {"item": "<markup>"}, {"day": 28}, {"due_day": 31},
    {"day": 24, "due_day": 23}, {"reply_days": -1}, {"amount_cents": True},
])
def test_order_validation(config, change):
    config["orders"][1].update(change)
    with pytest.raises(ValueError):
        engine.compare(config)


def test_config_isolation(config):
    original = deepcopy(config)
    report = engine.compare(config)
    assert original == config
    config["orders"].clear()
    assert report["config"] == original


def test_forged_causal_link_rejected_even_after_rehash(config):
    report = engine.compare(config)
    report["guarded"]["violations"][0]["handoff"] = 1
    report.pop("digest")
    report["digest"] = sha256(bundle.canonical(report)).hexdigest()
    with pytest.raises(ValueError, match="differs"):
        engine.verify(report)


def test_cli_check_both_outcomes(tmp_path, config):
    case, target = tmp_path / "input", tmp_path / "output"
    case.write_bytes(bundle.canonical(config))
    run = ["run", str(case), "-o", str(target)]
    assert engine.main(run) == 0
    assert engine.main(["verify", str(target)]) == 0
    assert engine.main(["check", str(target)]) == 1
    assert engine.main(run) == 2
    config["orders"][0]["due_day"] = 16
    case.write_bytes(bundle.canonical(config))
    fixed = tmp_path / "later"
    assert engine.main([*run[:-1], str(fixed)]) == 0
    assert engine.main(["check", str(fixed)]) == 0
    assert engine.main(["check", str(fixed), "--policy", "cached"]) == 1


def test_no_duplicate_json_or_extra_evidence(tmp_path):
    target = tmp_path / "trial"
    target.write_text('{"a":0,"a":1}')
    assert engine.main(["verify", str(target)]) == 2
    target.write_text('{"config":null,"cached":1}')
    assert engine.main(["check", str(target)]) == 2


def test_last_day_stock_and_deadline(config):
    config["orders"] = [dict(config["orders"][-1], day=25, due_day=30)]
    assert engine.compare(config)["guarded"]["verdict"] == "pass"
    config["orders"][0].update(day=26)
    report = engine.compare(config)["guarded"]
    assert report["metrics"]["completion_days"] is None
    assert report["metrics"]["missed_deliveries"] == 1
    assert all(e["day"] <= 30 for e in report["events"])


def test_earlier_reopening_preserves_workload_and_meets_promises(config):
    early = next(x for x in engine.examples()["cases"] if x["id"] == "early")
    assert early["config"] == dict(config, resume_day=10)
    assert early["guarded"]["verdict"] == "pass"
    assert early["guarded"]["metrics"]["completion_days"] == 8
    assert early["cached"]["metrics"] == engine.simulate(config, "cached")["metrics"]
