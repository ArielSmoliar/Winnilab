"""IDE handoff, exact replay and regression evidence shared with the CLI."""
from copy import deepcopy
from pathlib import Path

import pytest
from winnilab import bundle

from bring import forking, workspace

CASES = Path(__file__).resolve().parents[1] / "fork_cases"


def test_presets_packaged_and_independently_editable():
    presets = workspace.presets()
    assert list(presets) == ["Camera rental", "Library loans"]
    for case, name in zip(presets.values(), ("camera", "library"), strict=True):
        assert case == bundle.decode((CASES / f"{name}.json").read_bytes())
    presets["Camera rental"]["orders"].clear()
    assert len(workspace.presets()["Camera rental"]["orders"]) == 2


@pytest.mark.parametrize("scenario", ["Camera rental", "Library loans"])
@pytest.mark.parametrize("fault", ["lost_reply", "stale_read", "normal"])
@pytest.mark.parametrize("agent", forking.POLICIES)
def test_portable_comparisons_match_fresh_cases(scenario, fault, agent):
    case = workspace.presets()[scenario]
    case["orders"][0]["policy"] = agent
    operation = case["write"] if fault == "lost_reply" else case["read"]
    case["fault"] = None if fault == "normal" else dict(kind=fault, operation=operation, attempt=1)
    parent = workspace.run(case)
    original = bundle.canonical(parent)
    for checkpoint, snap in parent["checkpoints"].items():
        index = snap["agent"]["index"]
        for policy in forking.POLICIES:
            artifact = workspace.fork(parent, checkpoint, policy)
            baseline = deepcopy(case)
            baseline["orders"][index]["policy"] = policy
            branch = artifact["branch"]
            assert branch == forking.run(baseline)
            assert branch["checkpoints"][checkpoint] == snap
            assert artifact["comparison"]["fresh_digest"] == branch["digest"]
            assert artifact["comparison"]["matches_fresh"] is True
            restored = workspace.verify(bundle.decode(bundle.canonical(artifact)))
            assert restored == artifact
            assert bundle.canonical(restored["parent"]) == original
            if policy == case["orders"][index]["policy"]:
                assert bundle.canonical(branch) == original
    assert bundle.canonical(parent) == original


def repair():
    parent = workspace.run(workspace.presets()["Camera rental"])
    return workspace.fork(parent, "kit-42:checked", "recover")


def test_outcome_is_independent_of_replay_and_inputs_are_isolated():
    artifact = repair()
    parent = artifact["parent"]
    assert parent["verdict"] == "fail" and artifact["branch"]["verdict"] == "pass"
    unmatched = [row["id"] for row in artifact["comparison"]["alignment"]
                 if row["status"] == "parent_only"]
    assert unmatched == ["kit-42:retry"]
    late = workspace.fork(parent, "kit-43:checked", "recover")
    assert workspace.verify(late)["branch"]["verdict"] == "fail"
    late["parent"]["ledger"].clear()
    assert len(parent["ledger"]) == 3
    assert len(workspace.verify(artifact)["parent"]["ledger"]) == 3


@pytest.mark.parametrize("field,value", [
    (("format",), "winnilab-ide/2"),
    (("plugin",), "untrusted.agent"),
    (("checkpoint",), "kit-42:retry"),
    (("checkpoint",), "kit-43:checked"),
    (("policy",), "stop"),
    (("parent", "checkpoints", "kit-42:checked", "service", "fired"), 1),
    (("branch", "ledger", 0, "quantity"), True),
    (("branch", "digest"), "0" * 64),
    (("branch", "verdict"), "fail"),
    (("comparison", "matches_fresh"), 1),
    (("comparison", "alignment", 0, "id"), "unknown"),
])
def test_reject_inconsistent_or_unsupported_evidence(field, value):
    artifact = repair()
    cursor = artifact
    for key in field[:-1]:
        cursor = cursor[key]
    cursor[field[-1]] = value
    with pytest.raises(ValueError):
        workspace.verify(artifact)


def test_regression_preserves_inconclusive_and_stopped_outcomes():
    case = workspace.presets()["Camera rental"]
    case["fault"]["attempt"] = 99
    recorded = bundle.decode((CASES / "recorded.json").read_bytes())
    for config, verdict in ((case, "inconclusive"), (recorded, "stopped")):
        artifact = workspace.fork(workspace.run(config), "kit-42:checked", "recover")
        assert workspace.verify(artifact)["branch"]["verdict"] == verdict


def test_connected_agent_requires_the_same_explicit_decision_logic():
    def repair_decision(view):
        return {"decision": "recover", "memory": {"order": view["order"]["key"]}}

    policies = {"connected": repair_decision}
    case = workspace.presets()["Camera rental"]
    case["service"]["state"]["camera"] = 6
    parent = workspace.run(case, policies=policies)
    saved = workspace.fork(parent, "kit-42:sent", "connected", policies=policies)
    assert saved["branch"]["state"] == {"camera": 4}
    assert saved["branch"]["checkpoints"]["kit-43:sent"]["agent"]["memory"] == {"order": "kit-42"}
    assert workspace.verify(saved, policies=policies) == saved
    with pytest.raises(ValueError):
        workspace.verify(saved)
    with pytest.raises(ValueError):
        workspace.verify(saved, policies={"connected": lambda view: "retry"})


def test_combined_workspace_must_fit_even_if_reports_each_fit(monkeypatch):
    saved = repair()
    monkeypatch.setattr(bundle, "MAX_BYTES", len(bundle.canonical(saved)) - 1)
    assert forking.verify(saved["parent"]) == saved["parent"]
    assert forking.verify(saved["branch"]) == saved["branch"]
    with pytest.raises(ValueError, match="workspace"):
        workspace.verify(saved)
    with pytest.raises(ValueError, match="workspace"):
        workspace.fork(saved["parent"], saved["checkpoint"], saved["policy"])
