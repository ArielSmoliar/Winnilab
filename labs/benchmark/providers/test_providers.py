from collections import Counter
from copy import deepcopy
import json
from types import SimpleNamespace

import pytest

from labs.benchmark.pilot import batch
from labs.benchmark.scenarios.contract import digest
from winnilab.bundle import canonical

from . import adapters, fixture, plan, report, runner


def test_complete_rehearsal_and_replay(tmp_path):
    root = tmp_path / "private"
    seal = plan.freeze(root, **fixture.settings())
    assert runner.run(root, seal) == 3000
    out = tmp_path / "review"
    result = report.verify(root, seal, out)
    assert result["states"] == {"complete": 2740, "unsupported": 240, "turn-limit": 20}
    assert result["primary"] == 3000 and result["diagnostics"] == 0
    rows = [json.loads(line) for line in (out/"assignments.jsonl").read_text().splitlines()]
    for name in ("assignment_id", "attempt_id", "session_id"):
        assert len({row[name] for row in rows}) == 3000
    assert all(value == 3 for value in Counter(
        (row["scenario_id"], row["repetition"], row["prompt"], row["participant"],
         row["contract"], row["seed_block"]) for row in rows).values())
    assert len({row["scenario_id"] for row in rows}) == 50
    assert len({row["seed_block"] for row in rows}) == 10
    groups = [t for t in result["tables"] if t["scenario"] == "all"]
    assert len(groups) == 6
    for table in groups:
        assert table["assigned"] == 500 and len(table["measures"]) == 10
        ok = table["measures"]["completion"]["confirmed"]["numerator"]
        assert (ok == 0) == (table["configuration"] == "silent")
    assert all(x["primary_known_cents"] == 0 for x in result["spending"].values())
    assert len(json.loads((out/"profiles.json").read_text())["rows"]) == 366
    for estimate in json.loads((out/"estimates.json").read_text()):
        races = [t for t in estimate["tables"] if f'{t["family"]}.{t["condition"]}' in plan.CONCURRENT]
        assert len(races) == 8
        for table in races:
            for name in ("confirmed", "duplicate"):
                measure = table["measures"][name]
                assert measure["paired"]["matched"] == 0
                for cell in measure["by_config"].values():
                    assert cell["assigned"] == cell["denominator"] == cell["unknown"] == 10
                    assert cell["observed"] == cell["numerator"] == 0
    first = rows[0]
    path = root/(first["attempt_id"]+".json")
    record = json.loads(path.read_text())
    record["row"]["effects"]["commits"] += 1
    path.write_bytes(canonical(record))
    with pytest.raises(ValueError, match="replay"):
        report.verify(root, seal)


def test_config_identity_and_cost_limits():
    for mutation in ("same", "budget", "duplicate"):
        s = fixture.settings()
        if mutation == "budget":
            s["limits"]["spontaneous"]["max_calls"] = True
        elif mutation == "same":
            for pin in s["configs"]:
                pin["provider"] = "same"
        else:
            s["configs"][1] = s["configs"][0]
        with pytest.raises(ValueError):
            plan.compile_plan(**s)


def private(root, factory, primary=100):
    settings = fixture.settings()
    settings.update(live=True, seed=digest(["tests", "private"]))
    for cap in settings["limits"].values():
        cap.update(primary_cents=primary)
    for i, pin in enumerate(settings["configs"]):
        pin["provider"] = "test-a" if i < 2 else "test-b"
    seal = plan.freeze(root, **settings)
    providers = {p["id"]: (p, factory) for p in settings["configs"]}
    approval = dict(commitment=seal, readiness_reviewed=True, holdout_approved=True,
                    limits=settings["limits"])
    return seal, dict(live=True, providers=providers, approval=approval)


def test_no_implicit_dispatch(tmp_path):
    calls = []
    folder = tmp_path/"run"
    seal, options = private(folder, lambda: calls.append(True))
    wrong = deepcopy(options)
    wrong["providers"]["check"][0]["revision"] = "changed"
    for kw in ({}, dict(options, approval=None), wrong, dict(options, providers={})):
        with pytest.raises(ValueError):
            runner.run(folder, seal, **kw)
    with pytest.raises(ValueError, match="commitment"):
        runner.run(folder, "x", **options)
    assert not calls


def test_separate_caps_and_sessions(tmp_path):
    sessions = []

    def factory():
        sessions.append([])
        def provider(view):
            assert set(view) == {"prompt", "tools", "history"} and not view["history"]
            sessions[-1].append(view["prompt"])
            view["tools"].clear()
            return "stop", 1
        return provider
    folder = tmp_path/"run"
    seal, options = private(folder, factory, primary=1)
    runner.run(folder, seal, **options)
    assert len(sessions) == 2
    assert runner.run(folder, seal, resume=True, **options) == 0
    totals = report.verify(folder, seal)
    assert totals["states"]["missing"] >= 2938
    for counts in totals["spending"].values():
        assert counts["calls_reserved"] == counts["primary_known_cents"] == 1


def test_technical_retry_preserves_primary(tmp_path):
    called = []

    def provider(view):
        called.append(1)
        if len(called) == 1:
            raise batch.NoResponseBeforeDispatch
        return "stop", 1

    folder = tmp_path/"run"
    seal, options = private(folder, lambda: provider)
    runner.run(folder, seal, **options)
    original = next(p for p in folder.glob("t-*.json") if
                    json.loads(p.read_text())["row"]["status"] == "provider-timeout")
    before = original.read_bytes()
    row = json.loads(before)["row"]
    ident = row["assignment_id"]
    assert runner.run(folder, seal, diagnostic_id=ident, **options) == 1
    assert original.read_bytes() == before
    with pytest.raises(ValueError, match="already attempted"):
        runner.run(folder, seal, diagnostic_id=ident, **options)
    result = report.verify(folder, seal)
    assert result["primary"] == 3000 and result["states"]["provider-timeout"] == 1
    assert result["diagnostics"] == result["spending"][row["prompt"]]["diagnostic_known_cents"] == 1


def test_ambiguous_billing_and_interruption(tmp_path):
    folder = tmp_path/"run"
    seal, opts = private(folder, lambda: lambda view: ("stop", 2))
    with pytest.raises(ValueError, match="unverified price"):
        runner.run(folder, seal, **opts)
    with pytest.raises(ValueError, match="disputed"):
        runner.run(folder, seal, resume=True, **opts)

    def interrupt(view):
        raise KeyboardInterrupt
    folder = tmp_path/"crash"
    seal, opts = private(folder, lambda: interrupt)
    with pytest.raises(KeyboardInterrupt):
        runner.run(folder, seal, **opts)
    result = report.verify(folder, seal)
    assert result["states"]["quarantined"] == 1
    assert sum(c["calls_reserved"] for c in result["spending"].values()) == 1


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
def test_client_boundaries(provider):
    sent = []
    class Client:
        def with_options(self, **kw):
            assert kw == dict(max_retries=0, timeout=45)
            return SimpleNamespace(messages=self, responses=self)
        def create(self, **kw):
            sent.append(kw)
            return SimpleNamespace(output_text="stop", content=[SimpleNamespace(type="text", text="stop")])
    pin = dict(provider=provider, model="pinned-test")
    _, factory = adapters.adapter(pin, Client(), lambda response: 1)
    assert factory()({"prompt": "hello", "tools": [], "history": []}) == ("stop", 1)
    assert len(sent) == 1 and sent[0]["model"] == "pinned-test"
    assert "seed" not in json.dumps(sent)
