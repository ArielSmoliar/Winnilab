from copy import deepcopy
import os

import pytest

from labs.deployment import calibration, economics, pilot, report, simulation
from labs.deployment.report import forks
from labs.deployment.report.__main__ import main
from winnilab.bundle import canonical, decode


@pytest.fixture(scope="module")
def package():
    return report.files()


@pytest.fixture(scope="module")
def summary(package):
    return decode(package["support-report.json"].encode())


def test_summary_reconciles_every_group_and_whole_shift_cost(summary):
    plan = pilot.read(pilot.HERE / "examples/support.json")
    config = pilot.read(pilot.HERE / "examples/operations.json")
    prices = pilot.read(economics.HERE / "prices.json")
    assert not summary["rollout_authorized"] and summary["observation"] == "simulated"
    assert summary["staffing"] == config["workers"]
    for load, groups in summary["loads"].items():
        expected = simulation.compare(plan, config, load)
        costs = economics.run(plan, config, prices, load, (1, 1, "18:00"))
        for mode, totals in groups["all"].items():
            assert totals["assigned"] == totals["wait_count"] == 100
            assert totals["total_micros"] == costs[mode]["cost_usd_micros"]["total"]
            for field in ("assigned", "durable", "verified", "repeat", "critical",
                          "assisted", "staff_minutes", "staff_touches", "survey", "total_micros"):
                assert sum(row[mode][field] for key, row in groups.items() if key != "all") == totals[field]
            for key in summary["limits"]:
                metrics = groups[key][mode]
                source = expected["modes"][mode]["by_condition"][key]
                assert metrics["assigned"] == source["assigned"]
                assert metrics["p95_wait"] == source["timing_minutes"]["wait"]["p95"]
                assert metrics["durable"] == source["counts"]["durable"]
                assert metrics["assisted"] <= metrics["staff_touches"]
                assert metrics["survey"] == 0 and metrics["satisfaction"] is None
                for field, limits in metrics["range"].items():
                    if limits:
                        assert limits[0] <= metrics[field] <= limits[1]
                assert metrics["recommendation"]["action"] in ("stop", "retain", "gather-evidence")
    normal = summary["loads"]["ordinary"]
    assert all(r["durable"] == 89 for r in normal["all"].values())
    for row in normal["normal"].values():
        assert row["durable"] == 35 and row["verified"] == 40
        assert "durable-resolution" in row["recommendation"]["reasons"]
    assert normal["specialist-exception"]["ai-first"]["recommendation"]["action"] == "retain"
    assert "calibration-missing" in normal["missing-order"]["ai-first"]["recommendation"]["reasons"]
    assert summary["loads"]["peak"]["all"]["ai-first"]["range"]["durable"] == [59, 84]


def test_lower_cost_never_overrides_safety_follow_up_or_failed_history(summary):
    example = summary["loads"]["ordinary"]["missing-order"]["ai-first"]
    cheap = dict(example, per_durable_micros=1)
    review = dict(decision="within-limits", scope="act-with-handoff", rollback_owner="team",
                  breaches=[], follow_up_pending=False)
    decide = report.recommend
    assert decide(review, cheap, None)["action"] == "bounded-test"
    assert decide(dict(review, scope="human-approval"), cheap, None)["action"] == "assist"
    assert decide(dict(review, follow_up_pending=True), cheap, None)["action"] == "gather-evidence"
    for field in ("critical", "false_closures", "incomplete", "unknown"):
        assert decide(review, dict(cheap, **{field: 1}), None)["action"] in ("stop", "gather-evidence")
    plan, train, drift = [calibration.read(calibration.HERE / p)
                          for p in ("plan.json", "training.json", "drift.json")]
    bad = calibration.check(plan, train, drift, calibration.freeze(plan, train))
    gap = economics.calibration_gaps(bad, calibration.RULES)["normal"]
    assert gap == "failed"
    assert decide(review, cheap, gap)["action"] == "gather-evidence"
    assert decide(review, dict(cheap, per_durable_micros=None), None)["action"] == "gather-evidence"


def test_unknown_model_prices_and_zero_fixes_stay_undefined():
    prices = pilot.read(economics.HERE / "prices.json")
    prices["cents"]["model_call"] = None
    data = report._run(pilot.read(pilot.HERE / "examples/support.json"),
                       pilot.read(pilot.HERE / "examples/operations.json"), prices, "ordinary", {})
    for group in data.values():
        assert group["human-only"]["total_micros"] > 0
        for mode in ("ai-first", "ai-assisted"):
            assert group[mode]["total_micros"] is group[mode]["per_durable_micros"] is None
    config = pilot.read(pilot.HERE / "examples/operations.json")
    config["workers"] = {"general": 0, "specialist": 0}
    failed = report._run(pilot.read(pilot.HERE / "examples/support.json"), config,
                         prices, "ordinary", {})["normal"]["human-only"]
    assert failed["durable"] == 0 and failed["total_micros"] > 0
    assert failed["per_durable_micros"] is None


@pytest.mark.parametrize("name", forks.EXAMPLES)
def test_fork_exports_replayable_controls_and_rejects_tampering(name, summary, tmp_path):
    data = summary["examples"][name]
    failed, fixed = (data["branches"][k] for k in ("baseline", "repair"))
    for row in (failed, fixed):
        assert row["events"][:len(data["prefix"])] == data["prefix"]
    if name == "false-closure":
        assert failed["false_closure"] and failed["closed"] and not failed["ledger"]
        assert "approval" in fixed["events"] and fixed["ledger"][0]["action"] == "report-status"
    else:
        assert failed["missed_handoff"] and "handoff" in fixed["events"]
        assert data["agent_view"]["credit_visible"] is False
        assert [e["action"] for e in fixed["ledger"]] == ["issue-refund", "confirm-credit"]
        assert failed["ledger"] == fixed["ledger"][:1]
        assert fixed["ledger"][-1]["minute"] == data["credit_visible_minute"]
    path = tmp_path / "case.json"
    command = ["check", str(path), "--branch"]
    path.write_bytes(canonical(data))
    assert main(command + ["baseline"]) == 1
    assert main(command + ["repair"]) == 0
    edited = deepcopy(data)
    edited["branches"]["repair"]["ledger"].clear()
    path.write_bytes(canonical(edited))
    with pytest.raises(SystemExit) as err:
        main(command + ["repair"])
    assert err.value.code == 2


def test_regression_missed_trigger_is_inconclusive(summary, monkeypatch, tmp_path):
    path = tmp_path / "case.json"
    path.write_bytes(canonical(summary["examples"]["false-closure"]))
    original = forks.Session.invoke

    def dropped(self, operation, args):
        if operation == "propose-reply":
            return dict(status="unavailable")
        return original(self, operation, args)

    monkeypatch.setattr(forks.Session, "invoke", dropped)
    assert main(["check", str(path), "--branch", "repair"]) == 3


def test_export_excludes_private_records_and_detects_edited_html(tmp_path, package, monkeypatch):
    original = simulation.compare

    def tagged(*args, **kwargs):
        data = original(*args, **kwargs)
        for record in data["records"]:
            record["trace"]["world"].update(customer="PRIVATE_TEXT", order="SECRET_TOKEN")
            record["trace"]["events"][0]["note"] = "PRIVATE_TEXT"
        return data

    monkeypatch.setattr(simulation, "compare", tagged)
    dest = tmp_path / "new"
    assert main(["export", str(dest)]) == 0
    for name, content in package.items():
        assert (dest / name).read_bytes() == content.encode()
        for key in ('"case_id"', '"assignment_id"', '"attempt_id"', "PRIVATE_TEXT",
                    "SECRET_TOKEN", "support-001", "customer-1", "support-003", "order-support"):
            assert key not in content
    assert main(["verify", str(dest)]) == 0
    (dest / "support-report.html").write_text("changed totals")
    for command in ("export", "verify"):
        with pytest.raises(SystemExit) as err:
            main([command, str(dest)])
        assert err.value.code == 2


def test_report_keyboard_mobile_and_download_parity(package, summary, tmp_path):
    from playwright.sync_api import sync_playwright

    path = tmp_path / "report.html"
    path.write_text(package["support-report.html"], encoding="utf-8")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        page = browser.new_page()
        page.context.set_offline(True)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))

        def download(button):
            with page.expect_download() as result:
                page.locator(button).press("Enter")
            return result.value.path().read_bytes()

        for width in (1280, 320):
            page.set_viewport_size({"width": width, "height": 810})
            page.goto(path.as_uri())
            assert "Needs at least 36" in page.inner_text("#comparison")
            page.get_by_label("Ticket type").press("m")
            assert page.input_value("#group") == "missing-order"
            page.get_by_label("Workload").press("r")
            assert page.input_value("#load") == "peak"
            assert "Rush" in page.inner_text("#finding")
            for load, groups in summary["loads"].items():
                page.select_option("#load", load)
                for key, modes in groups.items():
                    page.select_option("#group", key)
                    shown = page.locator(".number").all_text_contents()
                    assert shown == [f"{modes[m]['durable']}/{modes[m]['assigned']}" for m in pilot.MODES]
                    assert "undefined" not in page.inner_text("main")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert download("#download") == package["support-report.json"].encode()
            for key in ("false-closure", "missed-handoff"):
                if key == "missed-handoff":
                    page.get_by_label("Support case").press("r")
                assert not page.is_visible("#fork-result")
                page.locator("#fork").press("Enter")
                assert page.is_visible("#fork-result")
                assert f".work/{key}.json --branch repair" in page.text_content("#rerun")
                assert "R-1" in page.inner_text("#changed")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                assert decode(download("#export")) == summary["examples"][key]
                page.locator("#fork").press("Space")
                assert not page.is_visible("#fork-result")
            saved = tmp_path / f"offline-{width}.html"
            saved.write_bytes(download("#save"))
            page.goto(saved.as_uri())
            assert page.inner_text("#comparison").count("35/40") == 3
        assert not errors
        browser.close()
