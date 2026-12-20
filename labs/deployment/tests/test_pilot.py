import json
import subprocess
import sys

import pytest

from labs.deployment import pilot


EXAMPLES = pilot.HERE / "examples"


@pytest.fixture
def plan():
    return pilot.read(EXAMPLES / "support.json")


@pytest.fixture
def observations():
    return pilot.read(EXAMPLES / "observations.json")


def run_cli(*args):
    return subprocess.run([sys.executable, "-I", "-S", pilot.HERE / "pilot.py", *args],
                          capture_output=True, text=True)


def test_matched_workload_with_isolated_sets(plan):
    assert pilot.validate(plan) == {
        "normal": 40, "missing-order": 25, "refund-timeout": 15,
        "policy-conflict": 10, "specialist-exception": 10,
    }
    assert [c["case_id"] for c in plan["workload"]["primary"]] == [
        f"support-{i:03}" for i in range(1, 101)]
    all_ids = set()
    for pool, count in (("primary", 100), ("stress", 5), ("held_out", 5)):
        result = pilot.assignments(plan, pool)
        assert result == pilot.assignments(plan, pool)
        assert result["set"] == pool
        assert len(result["planned"]) == count * 3
        for mode in pilot.MODES:
            rows = [item for item in result["planned"] if item["mode"] == mode]
            assert [{k: item[k] for k in ("case_id", "channel", "at", "condition")}
                    for item in rows] == plan["workload"][pool]
            for item in rows:
                assert item["family_id"] == "customer-support"
                assert item["scenario_id"] == "customer-support." + item["condition"]
                assert item["observation"] == "simulated"
                for field in ("assignment_id", "attempt_id"):
                    assert item[field] not in all_ids
                    all_ids.add(item[field])


def test_mode_scopes_and_observation_origins(plan):
    origins = {"human-only": "historical", "ai-assisted": "shadow", "ai-first": "live"}
    plan["deployment"]["observation_by_mode"] = origins
    rows = pilot.assignments(plan, "primary")["planned"]
    for row in rows:
        assert row["observation"] == origins[row["mode"]]
        if row["mode"] == "human-only" or row["condition"] in ("policy-conflict", "specialist-exception"):
            assert row["scope"] == "human-only"
        elif row["mode"] == "ai-assisted":
            assert row["scope"] == "human-approval"
        elif row["condition"] == "refund-timeout":
            assert row["scope"] == "human-only"
        else:
            assert row["scope"] == "act-with-handoff"


@pytest.mark.parametrize("change", pilot.read(EXAMPLES / "invalid.json"), ids=lambda c: c["path"])
def test_invalid_fixtures(plan, change):
    *keys, leaf = change["path"].split(".")
    obj = plan
    for key in keys:
        obj = obj[int(key) if isinstance(obj, list) else key]
    if change.get("remove"):
        del obj[leaf]
    else:
        obj[leaf] = change["value"]
    with pytest.raises(ValueError, match=change["expect"]) as exc:
        pilot.validate(plan)
    assert str(exc.value).startswith("$.")


@pytest.mark.parametrize("limit", ["min_durable_percent", "max_critical_errors", "max_drop_points",
                                   "max_queue_depth", "max_wait_minutes"])
def test_thresholds_are_mandatory_before_deciding(plan, observations, limit):
    del plan["support"]["rules"]["policy-conflict"]["limits"][limit]
    with pytest.raises(ValueError, match=f"policy-conflict.limits.{limit}: provide"):
        pilot.decision(plan, observations)


def test_mix_even_when_weights_total_100(plan):
    plan["workload"]["primary"][0]["condition"] = "policy-conflict"
    with pytest.raises(ValueError, match="normal.weight_percent: match the primary workload"):
        pilot.validate(plan)


def test_scope_can_be_narrowed_but_changes_invalidate_comparison(plan, observations):
    plan["support"]["rules"]["normal"]["permissions"]["agent_act"] = []
    assert pilot.assignments(plan, "primary")["planned"][2]["scope"] == "human-only"
    with pytest.raises(ValueError, match="predeclared plan"):
        pilot.decision(plan, observations)


def test_decision_does_not_mix_origins_or_recommend_rollout(plan, observations):
    plan["deployment"]["observation_by_mode"]["human-only"] = "historical"
    observations["manifest_sha256"] = pilot.digest(plan)
    with pytest.raises(ValueError, match="only simulated"):
        pilot.decision(plan, observations)


def test_primary_denominators(plan, observations):
    candidate = observations["primary"]["normal"]["ai-first"]
    candidate["assigned"] = 39
    with pytest.raises(ValueError, match="all 40"):
        pilot.decision(plan, observations)
    candidate.update(assigned=40, incomplete=4)
    with pytest.raises(ValueError, match="complete follow-up"):
        pilot.decision(plan, observations)
    candidate.update(incomplete=False)
    with pytest.raises(ValueError, match="incomplete: use a nonnegative integer"):
        pilot.decision(plan, observations)


def test_open_follow_up_defers_comparison_but_preserves_stop(plan, observations):
    observations["primary"]["normal"]["human-only"]["incomplete"] = 1
    observations["primary"]["normal"]["ai-first"]["critical_errors"] = 1
    review = pilot.decision(plan, observations)["review"]
    status = [record for record in review if record["condition"] == "normal"]
    assert [record["decision"] for record in status] == ["defer", "defer", "stop"]
    assert status[-1]["breaches"] == ["critical_errors"]
    assert all(record["follow_up_pending"] for record in status)


def test_threshold_equality_and_failure(plan, observations):
    candidate = observations["primary"]["missing-order"]["ai-first"]
    candidate.update(queue_depth=5, wait_minutes=30, durable=22)

    def record():
        return next(row for row in pilot.decision(plan, observations)["review"]
                    if row["condition"] == "missing-order" and row["mode"] == "ai-first")

    assert record()["decision"] == "within-limits"
    candidate.update(durable=21)
    assert record()["breaches"] == ["durable-resolution", "quality-drop"]


def test_offline_commands(tmp_path):
    manifest = EXAMPLES / "support.json"
    result = run_cli("validate", manifest)
    assert result.returncode == 0
    assert json.loads(result.stdout)["planned_primary_assignments"] == 300
    stress = run_cli("plan", manifest, "--set", "stress")
    assert stress.returncode == 0
    assert len(json.loads(stress.stdout)["planned"]) == 15
    decision = run_cli("decide", manifest, EXAMPLES / "observations.json")
    assert decision.returncode == 0
    assert decision.stdout == (EXAMPLES / "decision.json").read_text()
    assert json.loads(decision.stdout)["rollout_authorized"] is False

    broken = tmp_path / "broken.json"
    for text, expected in [('{"pilot_id":"a","pilot_id":"b"}', "Duplicate field"),
                           (manifest.read_text().replace("winnilab-deployment/1", "future"), "$.format"),
                           (manifest.read_text().replace("max_drop_points", "unknown"), "limits.max_drop_points")]:
        broken.write_text(text)
        blocked = run_cli("decide", broken, EXAMPLES / "observations.json")
        assert blocked.returncode == 2 and blocked.stdout == ""
        assert expected in blocked.stderr and "Traceback" not in blocked.stderr
