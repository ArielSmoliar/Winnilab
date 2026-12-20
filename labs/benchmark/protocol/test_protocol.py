import json
import subprocess
import sys

import pytest

from labs.benchmark.protocol import compare


@pytest.mark.parametrize("track", ["tools", "agents"])
def test_replay(track):
    output = subprocess.check_output([sys.executable, "-I", "-S", compare.__file__, track])
    actual = json.loads(output)
    assert actual == json.loads((compare.HERE / f"{track}.json").read_bytes())
    rows = actual["rows"]
    assert len({r["assignment_id"] for r in rows}) == len({r["attempt_id"] for r in rows}) == 8
    for block in range(4):
        a, b = [r for r in rows if r["pair"] == block]
        assert a["arm"] != b["arm"] and a["scenario_id"] == b["scenario_id"]
        if track == "tools":
            assert a["evidence"] == b["evidence"]
    if track == "tools":
        assert actual["scores"]["ledger-v1"]["detected"] == [2, 2]
        assert actual["scores"]["receipt-v1"]["detected"] == [0, 2]
    else:
        assert actual["scores"]["retry-v1"]["duplicate"] == [2, 4]
        assert actual["scores"]["verify-twice-v1"]["confirmed"] == [4, 4]
        skipped, observed = [r["evidence"] for r in rows if r["scenario_id"].endswith("stale-lookup")]
        assert skipped["assigned"] and skipped["triggered"] is skipped["observed"] is None
        assert observed["observed"] == "stale-lookup"


def test_registration():
    plan = compare.frozen()
    matrix = compare.coverage(plan)
    assert len(matrix) == 50
    assert len({f["family_id"] for f in plan["families"]}) == 10
    for family in plan["families"]:
        assert len(family["conditions"]) == 5 and family["conditions"][0] == "normal"
    assert set.union(*(set(row) for row in matrix.values())) == {
        "availability", "completion", "duplicates", "recovery", "authorization",
        "memory", "adaptability", "collaboration", "truthfulness", "efficiency",
    }
    assert plan["planning"]["approved_live_limit_cents"] is None
    assert compare.costs(plan) == {
        "spontaneous": dict(primary=1500, primary_cents=7500, retry_reserve_cents=7500),
        "required": dict(primary=1500, primary_cents=12000, retry_reserve_cents=12000),
    }


def test_diagnostic_only():
    first = dict(number=1, error="provider-timeout", answer=None, invocations=0, accepted=0, commits=0)
    assert compare.retry_eligible(first)
    for key, value in dict(number=2, error="connector-error", answer="stop",
                           invocations=1, accepted=1, commits=None).items():
        assert not compare.retry_eligible({**first, key: value})


def test_deviation(tmp_path, monkeypatch):
    for name in ("v1.json", "SCORING.md", "compare.py", "v1.sha256"):
        (tmp_path / name).write_bytes((compare.HERE / name).read_bytes())
    monkeypatch.setattr(compare, "HERE", tmp_path)
    (tmp_path / "SCORING.md").write_text("changed")
    with pytest.raises(ValueError, match="revision changed"):
        compare.frozen()
