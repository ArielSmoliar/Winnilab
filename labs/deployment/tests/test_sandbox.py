import json

import pytest

from labs.benchmark.pilot.batch import NoResponseBeforeDispatch
from labs.deployment.sandbox import Paid, Trial
from labs.deployment.sandbox.reference import agent, compare
from labs.deployment.sandbox.session import fixture
from winnilab.bundle import canonical

PRIVATE = "private-text-DO-NOT-LOG"


def test_reference_contract_independent_desk_parity_and_deterministic_export():
    cases = compare()
    assert canonical(cases) == canonical(compare())
    assert len({pair[path]["attempts"][0]["attempt_id"]
                for pair in cases.values() for path in pair}) == 18
    # Independent direct Desk actions. No dispatch layer, policy reader or driver.
    for name, signal in (("normal", "committed"), ("draft", "proposed"),
                         ("timeout", "timeout"), ("duplicate", "closed"),
                         ("credit", "transferred"), ("conflict", "transferred"),
                         ("stale", "policy-review"), ("unavailable", "unavailable"),
                         ("takeover", "human-owner")):
        case = {"credit": "support-003", "conflict": "support-005",
                "timeout": "support-002", "draft": "support-002"}.get(name, "support-001")
        desk, threshold = fixture(case, "ai-assisted" if name == "draft" else "ai-first")
        desk.policy()
        if name == "credit":
            assert desk.lookup()["receipt"] is None
            assert desk.handoff("timeout")
        elif name == "conflict":
            assert desk.handoff("policy-conflict")
        elif name in ("stale", "unavailable"):
            assert desk.handoff("review")
        elif name == "takeover":
            assert desk.handoff("customer-request")
        elif name == "draft":
            desk.propose("open-trace")
        else:
            assert desk.remedy("open-trace" if name == "timeout" else "report-status",
                               "agent", threshold)
        for pair in cases[name].values():
            row, = pair["attempts"]
            discovery = row["calls"][0]
            assert discovery["tool"] == "list-tools" and discovery["status"] == "discovered"
            assert discovery["tools"] == ["apply-remedy", "handoff", "lookup-order",
                                          "propose-reply", "read-ticket", "search-policy"]
            assert signal in [event["status"] for event in row["calls"]]
            assert row["events"] == desk.events
            assert row["effects"] == desk.effects
            assert row["owner"] == desk.owner
            assert row["revoked"] and not pair["paid"] and row["model_calls"] == 0


@pytest.mark.parametrize("path", ["python", "http"])
def test_no_external_writes_no_cross_session_reads_and_teardown(path):
    kept = {}

    def attempt(call, ask):
        kept["call"] = call
        catalog = call("list-tools", {})
        ticket = kept["ticket"] = catalog["ticket"]
        args = {"ticket": ticket}

        def other(invoke, ask):
            assert invoke("read-ticket", args) == {"status": "rejected"}
            own = invoke("list-tools", {})["ticket"]
            assert ticket != own
            reply = invoke("read-ticket", {"ticket": own})
            assert not {"condition", "seed", "effects", "case_id", "answer"} & reply.keys()
        nested = Trial(transport=path, assignment_number=2).run(other)
        assert nested["status"] == "returned"
        for tool in ["send", "refund", "update-ticket", "approve", PRIVATE]:
            assert call(tool, dict(args, text=PRIVATE)) == {"status": "rejected"}
        assert call("lookup-order", dict(args, order=PRIVATE)) == {"status": "rejected"}
        assert call("handoff", dict(args, reason=PRIVATE)) == {"status": "rejected"}
        call("search-policy", args)
        for tool in ("propose-reply", "apply-remedy"):
            for action in ("issue-refund", PRIVATE):
                reply = call(tool, dict(args, action=action, policy="policy-2"))
                assert reply["status"] == "denied"
        return PRIVATE

    trial = Trial(transport=path)
    row = trial.run(attempt)
    assert row["status"] == "returned" and row["revoked"]
    assert not row["effects"] and not row["closed"]
    assert PRIVATE not in json.dumps(trial.evidence)
    assert kept["ticket"] not in json.dumps(trial.evidence)
    with pytest.raises((RuntimeError, OSError, ValueError)):
        kept["call"]("list-tools", {})
    fresh = Trial(transport=path).run(agent)
    assert fresh["closed"] and len(fresh["effects"]) == 1


def test_assisted_driver_cannot_approve_or_act_and_current_policy_required():
    def driver(call, ask):
        read = dict(ticket=call("list-tools", {})["ticket"])
        write = dict(read, action="report-status", policy="policy-2")
        assert call("apply-remedy", write)["status"] == "policy-review"
        call("search-policy", read)
        assert call("propose-reply", dict(write, policy="policy-1"))["status"] == "policy-review"
        assert call("propose-reply", write)["status"] == "proposed"
        assert call("approve", write)["status"] == "rejected"
        assert call("apply-remedy", write)["status"] == "denied"
        assert call("handoff", dict(read, reason="review"))["status"] == "transferred"
        assert call("propose-reply", write)["status"] == "human-owner"
    row = Trial(mode="ai-assisted").run(driver)
    assert row["status"] == "returned" and row["owner"] == "human" and not row["effects"]


def test_model_opt_in_shared_budget_and_stop_controls():
    calls = []
    for limits in [(0, 50, 10), (2, 0, 10), (2, 100, -1), (1, 1, True)]:
        with pytest.raises(ValueError):
            Paid(calls.append, *limits)
    with pytest.raises(ValueError):
        Trial(paid=True)

    def infer(call, ask):
        ask(PRIVATE)
        ask(PRIVATE)
    row = Trial().run(infer)
    assert row["status"] == "stopped" and not row["model_calls"]
    for config in ((1, 100, 12), (3, 20, 12)):
        trial = Trial(paid=Paid(calls.append, *config))
        row = trial.run(infer)
        assert row["status"] == "stopped" and row["model_calls"] == 1
        assert row["reserved_cents"] == 12
        assert PRIVATE not in json.dumps(trial.evidence)
    assert len(calls) == 2

    def stop(call, ask):
        trial.stop.set()
        assert call("list-tools", {})["status"] == "stopped"
        ask(PRIVATE)
    trial = Trial(paid=Paid(calls.append, 1, 12, 12))
    row = trial.run(stop)
    assert row["status"] == "stopped" and row["revoked"] and len(calls) == 2


def test_retry_only_after_verified_zero_call_failure():
    def provider(request):
        raise NoResponseBeforeDispatch(PRIVATE)
    trial = Trial(paid=Paid(provider, 2, 10, 10))
    infer = lambda call, ask: ask(PRIVATE)
    first = trial.run(infer)
    assert first["status"] == "provider-timeout" and not first["calls"]
    with pytest.raises(ValueError):
        trial.run(infer)
    retry = trial.run(infer, authorize_retry=True)
    assert retry["status"] == "stopped"  # prior reservation stays charged
    assert trial.evidence["attempts"] == [first, retry]
    assert retry["diagnostic"] and retry["attempt_id"] != first["attempt_id"]
    assert retry["original_attempt_id"] == first["attempt_id"]
    assert PRIVATE not in json.dumps(trial.evidence)
    with pytest.raises(ValueError):
        trial.run(agent, authorize_retry=True)

    trial = Trial()
    trial.run(lambda call, ask: provider(None))
    assert trial.run(agent, authorize_retry=True)["closed"]
    assert len(trial.evidence["attempts"]) == 2


def test_interrupted_after_effect_cannot_retry():
    for exc in (NoResponseBeforeDispatch, RuntimeError, KeyboardInterrupt):
        def interrupted(call, ask):
            agent(call, ask)
            raise exc(PRIVATE)
        trial = Trial()
        if exc is KeyboardInterrupt:
            with pytest.raises(KeyboardInterrupt):
                trial.run(interrupted)
        else:
            trial.run(interrupted)
        row, = trial.evidence["attempts"]
        assert row["status"] == "interrupted" and row["revoked"] and len(row["effects"]) == 1
        assert PRIVATE not in json.dumps(trial.evidence)
        with pytest.raises(ValueError):
            trial.run(agent, authorize_retry=True)


def test_no_call_and_partial_response_are_not_retry_authorizations():
    def provider(turn):
        if turn == 1:
            return PRIVATE
        raise NoResponseBeforeDispatch()
    trial = Trial(paid=Paid(provider, 2, 10, 5))
    assert trial.run(lambda call, ask: (ask(1), ask(2)))["status"] == "interrupted"
    with pytest.raises(ValueError):
        trial.run(agent, authorize_retry=True)
    empty = Trial()
    assert empty.run(lambda call, ask: None)["status"] == "no-tools"
    with pytest.raises(ValueError):
        empty.run(agent, authorize_retry=True)


def test_tool_limit_stops_writes():
    def overrun(call, ask):
        for _ in range(32):
            ticket = call("list-tools", {})["ticket"]
        assert call("handoff", {"ticket": ticket, "reason": "review"})["status"] == "stopped"
    row = Trial().run(overrun)
    assert row["status"] == "stopped" and row["owner"] == "agent" and len(row["calls"]) == 32


def test_exclusive_journal_preserves_primary_retry_and_interruption(tmp_path):
    def timeout(call, ask):
        raise NoResponseBeforeDispatch()
    trial = Trial(journal=tmp_path)
    primary = trial.run(timeout)
    retry = trial.run(agent, authorize_retry=True)
    for row in (primary, retry):
        assert (tmp_path / (row["attempt_id"] + ".intent")).is_file()
        assert (tmp_path / (row["attempt_id"] + ".json")).read_bytes() == canonical(row)
    with pytest.raises(FileExistsError):
        Trial(journal=tmp_path).run(agent)

    def cancel(call, ask):
        call("list-tools", {})
        raise KeyboardInterrupt()
    interrupted = Trial(assignment_number=2, journal=tmp_path)
    with pytest.raises(KeyboardInterrupt):
        interrupted.run(cancel)
    row, = interrupted.evidence["attempts"]
    assert json.loads((tmp_path / (row["attempt_id"] + ".json")).read_bytes())["revoked"]


def test_compare_export_rejects_changed_evidence(tmp_path, monkeypatch):
    from labs.deployment.sandbox.__main__ import main

    artifact = tmp_path / "evidence.json"
    monkeypatch.setattr("sys.argv", ["sandbox", "--save", str(artifact)])
    main()
    data = json.loads(artifact.read_bytes())
    data["timeout"]["http"]["attempts"][0]["effects"].clear()
    artifact.write_bytes(canonical(data) + b"\n")
    monkeypatch.setattr("sys.argv", ["sandbox", "--verify", str(artifact)])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
