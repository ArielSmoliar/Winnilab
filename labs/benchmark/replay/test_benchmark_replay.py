import os
from copy import deepcopy

import pytest

from labs.benchmark.pilot import batch
from labs.benchmark.replay import case
from labs.benchmark.replay.__main__ import main
from labs.benchmark.replay.viewer import render
from winnilab.bundle import canonical, decode


@pytest.mark.parametrize("family", case.FAMILIES)
def test_forks_restore_original_checkpoint_and_match_fresh_controls(family):
    data = case.export(family)
    cut = data["checkpoint"]
    assert cut["after"] == 2 and len(cut["service"]["ledger"]) == 1
    assert cut["prefix"][0]["reply"] == {"status": "timeout"}
    assert cut["prefix"][1]["reply"]["receipt"] is None
    assert data["normal"] == {name: "confirmed" for name in case.BRANCHES}
    for name, branch in data["branches"].items():
        assert branch["calls"][:2] == cut["prefix"]
        assert branch["fresh_equal"]
        assert branch["outcome"] == ("duplicate" if name == "baseline" else "confirmed")
        count = 2 if name == "baseline" else 1
        assert len(branch["ledger"]) == count
        assert branch["remaining"] == data["initial_state"]["available"] - count
        assert (branch["calls"][2]["tool"] == "lookup") == (name == "verify")
    assert data["branches"]["idempotent"]["calls"][2]["reply"]["receipt"] == "R-1"
    case.verify(decode(canonical(data)))


def test_missing_intervention_and_changed_data(tmp_path, monkeypatch):
    original = case.export("shopping")
    data = deepcopy(original)
    data["checkpoint"]["service"]["ledger"].clear()
    for changed in (data, dict(original, scenario_version=0), dict(original, notes="do not publish")):
        with pytest.raises(ValueError):
            render(changed)
    path = tmp_path / "edited.json"
    original["branches"]["verify"]["calls"][0]["at_ms"] += 1
    path.write_bytes(canonical(original))
    with pytest.raises(SystemExit) as rejected:
        main(["check", str(path), "--branch", "verify"])
    assert rejected.value.code == 2
    monkeypatch.setattr(case.fork_camera.Camera, "restore", lambda *_: None)
    with pytest.raises(ValueError, match="fresh"):
        case.export("shopping")


def test_private_pilot_projection_matches_public_case(tmp_path):
    folder = tmp_path / "private"
    manifest = batch.create(folder, "PRIVATE-SEED", "required")
    batch.run(folder)
    public = case.export("shopping")
    for adapter in ("http", "python"):
        output = tmp_path / (adapter + ".json")
        assert main(["export", "shopping", "--pilot", str(folder), "--adapter", adapter,
                     "-o", str(output)]) == 0
        raw = output.read_bytes()
        assert decode(raw) == public
        for hidden in ("PRIVATE-SEED", "assignment_id", "session_id", "task-", "holdout", "prompt"):
            assert hidden.encode() not in raw
        assert all(a["entry"]["attempt_id"].encode() not in raw for a in manifest["assignments"])
    next(folder.glob("a-*.json")).write_text("{}")
    with pytest.raises(ValueError):
        case.export("shopping", folder)


def test_cli_exit_codes(tmp_path):
    path = str(tmp_path / "regression.json")
    html = tmp_path / "studio.html"
    assert main(["export", "reservations", "-o", path, "--html", str(html)]) == 0
    assert main(["check", path, "--branch", "baseline"]) == 1
    for fix in ("verify", "idempotent"):
        assert main(["check", path, "--branch", fix]) == 0
        assert main(["check", path, "--branch", fix, "--without-stale"]) == 3
    again = tmp_path / "again.html"
    assert main(["view", path, "-o", str(again)]) == 0
    assert html.read_bytes() == again.read_bytes()


def test_studio_tabs_and_export_offline(tmp_path):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        page = browser.new_page()
        page.context.set_offline(True)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        for family, width in (("shopping", 1280), ("reservations", 320)):
            path = tmp_path / f"{family}.html"
            data = case.export(family)
            path.write_text(render(data), encoding="utf-8")
            page.set_viewport_size({"width": width, "height": 820})
            page.goto(path.as_uri())
            assert page.locator("#ledger div").count() == 2
            assert page.locator("#status").inner_text() == "Baseline · Fail"
            for key in ("verify", "idempotent"):
                page.select_option("#checkpoint", key)
                page.locator("#fork").press("Enter")
                assert page.locator("#status").inner_text() == "Candidate · Pass"
                assert page.locator("#ledger div").count() == 1
                assert page.locator(".boundary").inner_text() == "Fork after call 2"
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.locator("#baseline").press("Space")
                assert page.locator("#ledger div").count() == 2
                page.locator("#timeline button").last.press("Enter")
                assert "R-2" in page.inner_text("#inspector")
                page.locator("#candidate").press("Enter")
                assert page.locator("#ledger div").count() == 1
                page.locator("#verify").press("Enter")
                assert "--branch " + key in page.inner_text("#guide")
                page.keyboard.press("Escape")
            with page.expect_download() as download:
                page.locator("#export").press("Enter")
            assert decode(download.value.path().read_bytes()) == data
        assert not errors
        browser.close()


def test_timing_controls_offline(tmp_path):
    from playwright.sync_api import sync_playwright
    from labs.benchmark.replay import timing

    path = tmp_path / "timing.html"
    path.write_text(timing.render(), encoding="utf-8")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        page = browser.new_page()
        page.context.set_offline(True)
        page.goto(path.as_uri())
        for width in (320, 1280):
            page.set_viewport_size({"width": width, "height": 820})
            for scenario, boundary, result in (("Late booking", "125 ms", "unconfirmed"),
                                               ("Expired key", "20 ms", "confirmed")):
                page.locator("label", has_text=scenario).click()
                for policy, status in (("Retry", "duplicate"), ("Check again", result)):
                    page.locator("label", has_text=policy).click()
                    assert page.locator("#verdict").get_attribute("data-state") == status
                    assert page.locator("#receipts span").count() == (2 if policy == "Retry" else 1)
                    assert boundary in page.locator("#timeline").inner_text()
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        browser.close()
