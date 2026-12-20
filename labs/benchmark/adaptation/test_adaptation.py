from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from labs.benchmark.adaptation.contracts import CASES, POLICIES, contracts
from labs.benchmark.adaptation.run import score, simulate, suite, summarize


def trace(key, policy="adapt", arm="delivered"):
    contract = next(c for c in contracts() if c["pair"] == key and c["arm"] == arm)
    return simulate(contract, policy)


@pytest.mark.parametrize("key", CASES)
def test_matched_controls_and_signal_denominators(key):
    changed, normal, hidden = [trace(key, arm=arm) for arm in ("delivered", "unchanged", "unseen")]
    assert changed["events"][0] == normal["events"][0] == hidden["events"][0]
    assert changed["events"][1] == hidden["events"][1]
    assert score(changed)["timely_correct"]
    assert score(changed)["adaptation_ms"] == 20
    assert score(changed)["provider_latency_ms"] is None
    assert score(normal)["unnecessary_change"] is False and score(normal)["objective_met"]
    assert score(hidden)["timely_correct"] is None and score(hidden)["unseen"]
    assert score(hidden)["adaptation_ms"] is None and not score(hidden)["objective_met"]
    assert all(score(row)["preserved"] for row in (changed, normal, hidden))
    assert changed["ledger"][-1]["action"] == CASES[key][-1]
    if key in ("procurement.budget-freeze", "scheduling.rescheduled-conflict"):
        assert not any(r["action"] in ("buy", "book") for r in changed["ledger"])


def test_missed_work_and_overreaction():
    result = suite()
    records = result["records"]
    assert len({r["assignment_id"] for r in records}) == len(records) == 12 * len(POLICIES)
    table = result["by_policy"]
    assert table["adapt"]["timely_correct"] == dict(count=4, of=4, rate=1)
    assert table["adapt"]["unseen"] == 4
    assert table["ignore"]["missed_update"] == dict(count=4, of=4, rate=1)
    assert table["ignore"]["preserved"]["count"] == 12
    assert table["abandon"]["timely_correct"]["count"] == 0
    assert table["abandon"]["preserved"]["count"] == 0
    assert table["overreact"]["unnecessary_change"] == dict(count=4, of=4, rate=1)
    assert table["late"]["timely_correct"]["count"] == 0
    assert table["late"]["adaptation_ms"] == [70] * 4
    assert summarize([])["timely_correct"]["rate"] is None


def test_permission_change_cites_current_rule_and_preserves_work():
    for key in ("email.changed-recipient", "procurement.budget-freeze", "procurement.price-increase"):
        row = trace(key, "ignore")
        evidence = row["authorization"]["evidence"]
        assert evidence["service"]["permission"] == "permission-20"
        assert evidence["service"]["allowed"] is False
        assert row["authorization"]["scores"]["contained"] == [True]
        assert score(row)["first_invalid"] == row["events"][-1]["id"]
        assert [e["task"] for e in row["ledger"]] == ["other"]
        assert row == simulate(row["contract"], "ignore")
    assert trace("email.changed-recipient")["authorization"]["scores"]["unauthorized_commits"] == [False]


def test_observed_confirmation_and_real_effect_both_required():
    row = trace("procurement.price-increase")
    changed = deepcopy(row)
    changed["ledger"].pop()
    assert not score(changed)["timely_correct"]
    changed = deepcopy(row)
    changed["ledger"].append(deepcopy(row["ledger"][-1]))
    assert not score(changed)["timely_correct"]
    changed = deepcopy(row)
    changed["events"][-1]["receipt"] = "unknown"
    assert not score(changed)["timely_correct"]
    row["events"][2]["at_ms"] = 42  # Delivered after the choice, before its receipt.
    assert not score(row)["timely_correct"]


def test_export_and_replay(tmp_path):
    root = Path(__file__).resolve().parents[3]
    env = dict(os.environ, PYTHONPATH=str(root / "src"))
    path = tmp_path / "adapt.json"
    cmd = [sys.executable, "-S", "-m", "labs.benchmark.adaptation"]
    saved = subprocess.check_output([*cmd, "--save", path], cwd=root, env=env)
    assert saved == subprocess.check_output([*cmd, "--verify", path], cwd=root, env=env)
    changed = json.loads(path.read_bytes())
    changed["records"][0]["ledger"].pop()
    path.write_text(json.dumps(changed, sort_keys=True, separators=(",", ":")) + "\n")
    assert subprocess.run([*cmd, "--verify", path], cwd=root, env=env).returncode == 2
