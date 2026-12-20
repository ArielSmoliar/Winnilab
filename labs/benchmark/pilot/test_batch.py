import json

import pytest

from labs.benchmark.controls.services import transact
from labs.benchmark.pilot import batch
from labs.benchmark.pilot.adapters import connect
from labs.benchmark.pilot.matrix import plan, estimate
from labs.benchmark.scenarios import validate_participant


def test_full_pair_replay(tmp_path):
    output = []
    for i in range(2):
        folder = tmp_path / str(i)
        manifest = batch.create(folder, "361", "spontaneous")
        assert len(manifest["cases"]) == 15
        assert len({a["entry"]["assignment_id"] for a in manifest["assignments"]}) == 60
        for case in manifest["cases"].values():
            validate_participant(case["evaluator"]["manifest"], case["participant"],
                                 case["evaluator"]["seed"])
        assert batch.run(folder)["complete"] == 60
        assert batch.verify(folder)["missing"] == 0
        output.append((folder / "rows.jsonl").read_bytes())
        result = json.loads((folder / "summary.json").read_text())
        assert result["paths"] == {"python": 30, "http": 30}
        assert result["scores"]["categories"] == dict(confirmed=34, duplicate=12, missing=6, unconfirmed=8)
        assert result["effects"]["excess_units"] == 12
        assert result["scores"]["exposure"]["count"] == 16
        assert result["availability"]["verified"]["numerator"] == 60
        assert result["discrepancies"] == []
    assert output[0] == output[1]
    assert estimate()["per_configuration"] == 500 and estimate()["per_group"] == 3500
    assert estimate()["groups"]["required"]["primary_cap_cents"] == 28000
    next(folder.glob("a-*.json")).write_text("{}")
    with pytest.raises(ValueError, match="evidence discrepancy"):
        batch.verify(folder)


def test_interrupt_before_and_after_commit(tmp_path):
    folder = tmp_path / "order"
    batch.create(folder, "361", "required")
    assert batch.run(folder, cancelled=lambda: True)["started"] == 0
    dispatched = []

    def crash(result):
        assert result["evidence"]["ledger"]
        dispatched.append(result["session"]["assignment_id"])
        raise InterruptedError

    with pytest.raises(InterruptedError):
        batch.run(folder, resume=True, after=crash)
    counts = batch.run(folder, resume=True, after=lambda row: dispatched.append(
        row["session"]["assignment_id"]))
    assert len(set(dispatched)) == len(dispatched) == 60
    assert counts["quarantined"] == 1 and counts["complete"] == 59
    with pytest.raises(ValueError, match="unresolved"):
        batch.verify(folder)


def test_stop_records(tmp_path):
    folder = tmp_path / "stops"
    batch.create(folder, "s", "spontaneous")
    errors = iter([NotImplementedError(), batch.RateLimited(), KeyboardInterrupt()])

    def interrupt(*args):
        raise next(errors)
    assert batch.run(folder, runner=interrupt)["rate-limited"] == 1
    counts = batch.run(folder, resume=True, runner=interrupt)
    assert counts["cancelled"] == counts["unsupported"] == 1
    assert counts["started"] == 3
    (folder / "manifest.json").write_text("{}")
    with pytest.raises(ValueError, match="commitment"):
        batch.read(folder)


def test_limits_and_attempts(tmp_path):
    limit = batch.Limits(2, 10)
    limit.reserve(8)
    with pytest.raises(ValueError):
        limit.reserve(None)
    with pytest.raises(ValueError):
        limit.reserve(3)
    limit.reserve(2)
    with pytest.raises(ValueError):
        limit.reserve(0)
    folder = tmp_path / "d"
    manifest = batch.create(folder, "d", "required")
    def timeout(*args):
        raise batch.NoResponseBeforeDispatch

    assert batch.run(folder, runner=timeout)["provider-timeout"] == 1
    batch.record_retry(folder, manifest["assignments"][0], "retry-1", 25)
    assert batch.summary(folder, manifest)["diagnostic_cents"] == 25
    with pytest.raises(FileExistsError):
        batch.record_retry(folder, manifest["assignments"][0], "retry-2", 25)


@pytest.mark.parametrize("kind", ["python", "http"])
def test_isolation_and_cleanup(kind):
    batch_plan = plan()
    case = batch_plan["cases"]["shopping.normal"]["evaluator"]
    with pytest.raises(TimeoutError):
        with connect(case, lambda *args: {}, kind) as invoke:
            with pytest.raises(ValueError):
                invoke("lookup", dict(task_id="other"))
            raise TimeoutError()
    with pytest.raises((RuntimeError, OSError)):
        invoke("lookup", dict(task_id=case["task_id"]))
    for _ in range(2):
        trace = transact(case, "verify", lambda c, b: connect(c, b, kind))
        assert trace["ledger"][0]["receipt"] == "R-1" and trace["source"]["state"][case["item"]] == 3


def test_sdk_dispatch():
    pytest.importorskip("agents")
    pytest.importorskip("google.adk")
    batch_plan = plan()
    for name in ("shopping.stale-lookup", "reservations.late-commit", "refunds.racing-workers"):
        case = batch_plan["cases"][name]["evaluator"]
        for policy in case["expected"]:
            reference = transact(case, policy)
            for kind in ("adk", "openai", "http"):
                with connect(case, lambda *args: {}, kind) as adapter:
                    assert adapter("list-tools", {}) == case["manifest"]["tools"]
                assert transact(case, policy, lambda c, b: connect(c, b, kind)) == reference


def test_discovery_mismatch_stops_before_invocation():
    from contextlib import contextmanager
    from labs.benchmark.pilot.matrix import execute

    @contextmanager
    def incomplete(case, backend, kind):
        def send(name, args):
            assert name == "list-tools"
            return case["manifest"]["tools"][:1]
        yield send

    batch_plan = plan()
    with pytest.raises(ValueError, match="discovery"):
        execute(batch_plan, batch_plan["assignments"][0], transport=incomplete)
