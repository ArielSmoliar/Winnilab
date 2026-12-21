import json
import pytest

from labs.benchmark.pilot import batch, dispatch


def seal(folder, **changes):
    settings = dict(seed="private-seed-for-local-fake-provider-tests", prompt="spontaneous",
                    configs=["A", "B"], max_calls=600, max_cents=600, ceiling=2, live=True)
    spec = dispatch.prepare(**(settings | changes))
    return dispatch.create(folder, spec)


def registered(fn):
    return dict(live=True, providers={"A": fn, "B": fn}, announce=lambda _: None)


def test_no_external_calls_without_complete_approval(tmp_path):
    folder = tmp_path / "trial"
    for kw in (dict(ceiling=None), dict(max_calls=0), dict(max_cents=1), dict(ceiling=True),
               dict(seed="public")):
        with pytest.raises(ValueError):
            seal(folder, **kw)
    digest = seal(folder)
    with pytest.raises(ValueError, match="explicit live"):
        dispatch.run(folder, digest)
    with pytest.raises(ValueError, match="reviewed"):
        dispatch.run(folder, digest, live=True)
    with pytest.raises(ValueError, match="commitment"):
        dispatch.run(folder, "mismatch", **registered(lambda _: pytest.fail()))
    assert dispatch.verify(folder, digest)["started"] == 0
    with dispatch.exclusive(folder), pytest.raises(BlockingIOError):
        dispatch.run(folder, digest, **registered(lambda _: pytest.fail()))


@pytest.mark.parametrize("cap", [{"max_cents": 3}, {"max_calls": 1}])
def test_reservations_survive_restart(tmp_path, cap):
    folder = tmp_path / "trial"
    digest = seal(folder, **cap)
    observed = []

    def fake(view):
        assert set(view) == {"prompt", "tools", "history"}
        observed.append(view)
        return dispatch.fixture(view)

    first = dispatch.run(folder, digest, **registered(fake))
    assert first["budget_exhausted"] and first["reserved_cents"] == 2
    assert first["budget-exhausted"] == 1
    assert dispatch.run(folder, digest, resume=True, **registered(fake)) == first
    assert len(observed) == 1
    next(folder.glob("*.call")).write_text("{}")
    with pytest.raises(ValueError, match="reservation"):
        dispatch.verify(folder, digest)


def test_cancel_rate_limit_and_interrupt_after_write(tmp_path):
    folder = tmp_path / "trial"
    digest = seal(folder)
    def limited(view):
        raise batch.RateLimited

    def lost(view):
        if view["history"]:
            raise InterruptedError("lost after store operation")
        return dispatch.fixture(view)

    assert dispatch.run(folder, digest, cancelled=lambda: True, **registered(limited))["started"] == 0
    state = dispatch.run(folder, digest, **registered(limited))
    assert state["rate-limited"] == 1
    with pytest.raises(InterruptedError):
        dispatch.run(folder, digest, resume=True, **registered(lost))
    assert dispatch.verify(folder, digest)["quarantined"] == 1
    final = dispatch.run(folder, digest, resume=True, **registered(dispatch.fixture))
    assert (final["complete"], final["unsupported"], final["quarantined"], final["rate-limited"]) == (54, 4, 1, 1)
    assert final["started"] == final["planned"] == final["complete"] + final["stopped"] == 60
    export = tmp_path / "export"
    assert dispatch.verify(folder, digest, export) == final
    raw = (export / "rows.jsonl").read_text()
    assert len(raw.splitlines()) == 60
    assert not any(word in raw for word in ("task-", "assignment_id", "scenario", "receipt", "history"))


def test_fixture_replays_offline_and_rejects_changes(tmp_path, monkeypatch):
    folder = tmp_path / "trial"
    digest = seal(folder, live=False, prompt="required")
    with pytest.raises(ValueError):
        dispatch.run(folder, digest, **registered(dispatch.fixture))
    counts = dispatch.run(folder, digest)
    assert counts["complete"] == 56 and counts["unsupported"] == 4
    monkeypatch.setattr(dispatch, "fixture", lambda _: pytest.fail("model call during replay"))
    assert dispatch.verify(folder, digest) == counts
    result = next(folder.glob("a-*.json"))
    record = json.loads(result.read_text())
    record["evidence"]["ledger"].append({"forged": True})
    result.write_bytes(dispatch.canonical(record))
    with pytest.raises(ValueError, match="service replay"):
        dispatch.verify(folder, digest)


def test_preflight_read_does_not_suppress_timeout():
    plan = dispatch.matrix.plan()
    name = "reservations.late-commit"
    job = next(a for a in plan["assignments"] if a["scenario_id"] == name)
    result = dispatch.trial(plan["cases"][name], job,
                            lambda i, _: (["lookup", "reserve", "stop"][i], 0))
    assert result["evidence"]["calls"][1]["reply"]["status"] == "timeout"
    assert result["outcome"] == "unconfirmed" and len(result["evidence"]["ledger"]) == 1


def test_diagnostic_never_replaces_primary_and_must_fit_budget(tmp_path):
    folder = tmp_path / "trial"
    digest = seal(folder)
    def timeout(view):
        raise batch.NoResponseBeforeDispatch

    first = dispatch.run(folder, digest, **registered(timeout))
    assert first["provider-timeout"] == 1
    slot = first["started"] - 1
    result = dispatch.run(folder, digest, diagnostic_slot=slot, **registered(dispatch.fixture))
    assert result["complete"] == 0 and result["provider-timeout"] == 1
    assert result["diagnostic_count"] == 1 and result["diagnostic_confirmed_cents"] >= 2
    assert result["reserved_cents"] == result["diagnostic_reserved_cents"] + 2
    assert dispatch.verify(folder, digest) == result
    with pytest.raises(ValueError, match="previous retry"):
        dispatch.run(folder, digest, diagnostic_slot=slot, **registered(dispatch.fixture))
    folder = tmp_path / "second"
    digest = seal(folder, max_calls=1)
    dispatch.run(folder, digest, **registered(timeout))
    with pytest.raises(ValueError, match="insufficient"):
        dispatch.run(folder, digest, diagnostic_slot=slot, **registered(dispatch.fixture))


def test_no_diagnostic_after_a_service_call(tmp_path):
    folder = tmp_path / "trial"
    digest = seal(folder)
    def interrupted(view):
        if view["history"]:
            raise batch.NoResponseBeforeDispatch
        return dispatch.fixture(view)

    state = dispatch.run(folder, digest, **registered(interrupted))
    assert state["calls_reserved"] == 2
    with pytest.raises(ValueError, match="first-turn"):
        dispatch.run(folder, digest, diagnostic_slot=state["started"] - 1, **registered(dispatch.fixture))


def test_untrusted_charge_halts_future_calls(tmp_path):
    folder = tmp_path / "trial"
    digest = seal(folder)
    with pytest.raises(ValueError, match="charge"):
        dispatch.run(folder, digest, **registered(lambda _: ("stop", 3)))
    with pytest.raises(ValueError, match="dispute"):
        dispatch.run(folder, digest, resume=True, **registered(lambda _: pytest.fail()))


def test_cli_dry_run_and_sealed_limits(tmp_path, monkeypatch, capsys):
    from labs.benchmark.pilot.__main__ import main
    def cli(*args):
        monkeypatch.setattr("sys.argv", ["pilot", *map(str, args)])
        return main()
    assert cli() == 0
    assert json.loads(capsys.readouterr().out)["planned"] == 60
    folder = tmp_path / "cli"
    assert cli("plan", folder, "--metered", "--max-calls", 1,
               "--max-cents", 5, "--ceiling-cents", 1) == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan["primary"] == 60 and plan["cost_range_cents"] == [0, 1]
    args = (folder, "--metered", "--commitment", plan["commitment"])
    assert cli("run", *args) == 1
    with pytest.raises(SystemExit):
        cli("resume", *args, "--max-calls", 100)
    assert cli("resume", *args) == 1
    assert cli("verify", *args, "--export", tmp_path / "public") == 1
    with pytest.raises(SystemExit):
        cli("run", *args, "--live")
