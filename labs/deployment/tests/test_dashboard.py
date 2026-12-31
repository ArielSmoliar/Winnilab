"""Public decision report, tested against independent simulator and bill outputs."""
import json
import os
from pathlib import Path

import pytest

from labs.deployment import dashboard, economics, pilot
from labs.deployment.dashboard.__main__ import main


@pytest.fixture(scope="module")
def exported(tmp_path_factory):
    out = tmp_path_factory.mktemp("study") / "public"
    dashboard.export(out)
    return out


@pytest.fixture(scope="module")
def result(exported):
    return json.loads((exported / "dashboard.json").read_bytes())


def test_totals_by_mode_and_ticket_match_paid_roster_and_economics(result):
    plan = pilot.read(pilot.HERE / "examples/support.json")
    config = pilot.read(pilot.HERE / "examples/operations.json")
    prices = pilot.read(economics.HERE / "prices.json")
    assert result["plan_sha256"] == pilot.digest(plan)
    assert result["rollout_authorized"] is False
    for load, data in result["loads"].items():
        expected = economics.run(plan, config, prices, load, (1, 1, "18:00"))
        for mode in pilot.MODES:
            row = data["groups"]["all"][mode]
            assert row["assigned"] == 100
            for key in ("assigned", "durable", "reopened", "complete", "total_micros",
                        "critical", "staff_minutes", "resolution_breaches", "unserved_followups"):
                assert row[key] == sum(g[mode][key] for k, g in data["groups"].items() if k != "all")
            bill = data["costs"][mode]
            assert sum(bill["items"].values()) == row["total_micros"]
            assert row["per_durable_micros"] == round(expected[mode]["cost_usd_micros"]["per_durable"])
            assert sum(s["busy_minutes"] for s in bill["skills"].values()) == row["staff_minutes"]
            assert all(s["staffed_hours"] == (125 if load == "outage" else 150)
                       for s in bill["skills"].values())
    normal = result["loads"]["ordinary"]["groups"]["normal"]["ai-first"]
    assert normal["durable"] == 35 and normal["required"] == 36
    assert normal["decision"] == "stop"
    assert result["loads"]["ordinary"]["costs"]["ai-first"]["roi_basis_points"] < 0
    rush = result["rush"]
    assert rush["ai-first"]["per_durable_micros"] < rush["human-only"]["per_durable_micros"]
    assert not rush["ai-first"]["within_pilot_limits"]
    assert rush["ai-first"]["unserved_followups"] == 2
    assert result["holdout"]["normal"]["n"] == 10
    assert result["holdout"]["normal"]["interval_basis_points"] == [5958, 9821]


def test_investment_examples_and_unknowns():
    assert dashboard.roi(500, 550, 50, 80, 80) == -10000
    assert dashboard.roi(500, 500, 50, 80, 80) == 0
    assert dashboard.roi(500, 450, 50, 80, 80) == 10000
    for bad in (None, 0):
        assert dashboard.roi(500, 550, bad, 80, 80) is None
    assert dashboard.roi(500, None, 50, 80, 80) is None
    assert dashboard.roi(500, 450, 50, 80, 70) is None
    assert dashboard.roi(500, 450, 50, 0, 0) is None
    assert dashboard.interval(0, 0) is None


def test_scope_is_blocked_by_capacity_safety_observation_or_calibration():
    row = dict(recommendation=dict(action="bounded-test", reasons=[]),
               critical=0, false_closures=0, incomplete=0, unserved_followups=0,
               unknown=0, per_durable_micros=1)
    assert dashboard.decision(row, 1)[0] == "bounded-test"
    for flag in ("unserved_followups", "critical", "false_closures", "incomplete", "unknown"):
        assert dashboard.decision(dict(row, **{flag: 1}), 1)[0] in ("stop", "gather-evidence")
    assert dashboard.decision(row, 0)[0] == "stop"
    failed = dict(row, recommendation=dict(action="bounded-test", reasons=["calibration-failed"]))
    assert dashboard.decision(failed, 1)[0] == "gather-evidence"


def test_rebuild_and_reject_tampering(exported, tmp_path):
    assert main(["verify", str(exported)]) == 0
    other = tmp_path / "other"
    assert main(["export", str(other)]) == 0
    for f in other.iterdir():
        assert f.read_bytes() == (exported / f.name).read_bytes()
        for token in ("customer-", "order-support", "c-000016", '"case_id"', '"ledger"'):
            assert token not in f.read_text(encoding="utf-8")
    extra = other / "private.json"
    extra.write_text("{}")
    with pytest.raises(ValueError):
        dashboard.verify(other)
    extra.unlink()
    (other / "dashboard.html").write_text("changed")
    for command in ("export", "verify"):
        with pytest.raises(SystemExit) as exc:
            main([command, str(other)])
        assert exc.value.code == 2


def test_reject_symlink_even_when_target_matches(exported, tmp_path):
    (tmp_path / "dashboard.html").write_bytes((exported / "dashboard.html").read_bytes())
    try:
        (tmp_path / "dashboard.json").symlink_to(exported / "dashboard.json")
    except (OSError, NotImplementedError):
        pytest.skip("This account cannot create symlinks")
    with pytest.raises(ValueError):
        dashboard.verify(tmp_path)


def test_missing_model_price_keeps_known_lines_and_suppresses_estimates(monkeypatch):
    read = pilot.read

    def with_missing_model(path):
        data = read(path)
        if path == economics.HERE / "prices.json":
            data["cents"]["model_call"] = None
        return data

    monkeypatch.setattr(pilot, "read", with_missing_model)
    report = dashboard.files()
    study = json.loads(report["dashboard.json"])
    arm = study["loads"]["ordinary"]["costs"]["ai-first"]
    assert arm["items"]["tools"] > 0
    assert arm["missing"] == ["model"]
    assert arm["total_micros"] is arm["roi_basis_points"] is None
    assert study["rush"]["ai-first"]["per_durable_micros"] is None
    assert b"Unknown" in report["dashboard.html"]


def test_keyboard_phone_and_export_parity(exported, result):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        page = browser.new_page(java_script_enabled=False)
        page.context.set_offline(True)
        for width in (320, 1280):
            page.set_viewport_size({"width": width, "height": 840})
            page.goto((exported / "dashboard.html").as_uri())
            assert page.locator("h1").inner_text() == "Hold AI expansion"
            page.locator("a[href='#refund']").first.press("Enter")
            assert page.url.endswith("#refund")
            page.locator("summary").first.press("Space")
            assert page.locator("details").first.get_attribute("open") is not None
            page.evaluate("document.querySelectorAll('details').forEach(el=>el.open=true)")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            for load, data in result["loads"].items():
                costs = page.locator(f"#cost-{load} tr[data-field=total] td")
                assert costs.all_text_contents() == [
                    f'${data["costs"][m]["total_micros"] / 1000000:,.2f}' for m in pilot.MODES]
                for key, modes in data["groups"].items():
                    visible = page.locator(f"#{load}-{key} tr[data-field=durable] td")
                    assert visible.all_text_contents() == [str(modes[m]["durable"]) for m in pilot.MODES]
            with page.expect_download() as download:
                page.locator("a[download]").press("Enter")
            assert Path(download.value.path()).read_bytes() == (exported / "dashboard.json").read_bytes()
        browser.close()
