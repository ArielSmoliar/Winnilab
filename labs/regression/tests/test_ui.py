"""Run the offline UI against all 42 Python histories, including the exported files."""
import os
from pathlib import Path

import pytest

from regression import archive, replay
from regression.gate import grid
from regression.handlers import HANDLERS
from winnilab import bundle

pw = pytest.importorskip("playwright.sync_api")
DEMO = Path(__file__).resolve().parents[3] / "docs/demos/m7.html"


@pytest.fixture(scope="module")
def browser():
    with pw.sync_playwright() as playwright:
        b = playwright.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        yield b
        b.close()


@pytest.fixture
def page(browser):
    p = browser.new_page(viewport={"width": 1440, "height": 950}, reduced_motion="reduce")
    errors = []
    p.context.set_offline(True)
    p.on("pageerror", lambda exc: errors.append(str(exc)))
    p.on("request", lambda req: errors.append(req.url) if req.url.startswith(("https:", "http:")) else None)
    p.set_default_timeout(12000)
    p.goto(DEMO.as_uri())
    yield p
    p.context.close()
    assert not errors


@pytest.mark.parametrize("case", list(grid()), ids=lambda c: f'{c["fault"]}-{c["arrival_ms"]}-{c["ttl_ms"]}')
def test_saved_runs_match_and_reopen(page, case):
    page.select_option("#fault", case["fault"])
    if case["fault"] == "late":
        page.select_option("#arrival", str(case["arrival_ms"]))
    page.select_option("#ttl", str(case["ttl_ms"]))
    for name in HANDLERS:
        expected = archive(case, name)
        page.select_option("#handler", name)
        assert page.inner_text(f"#{name}-status").lower() == expected["result"]["status"]
        with page.expect_download() as download:
            page.click("#export")
        data = download.value.path().read_bytes()
        assert data == bundle.canonical(expected)
        assert replay(bundle.decode(data)) == expected["result"]
        page.set_input_files("#file", download.value.path())
        pw.expect(page.locator("#import-note")).to_contain_text(f"Matched the saved {name.title()} run")
        assert page.input_value("#handler") == name


def test_walkthrough_keyboard_and_corruption(page):
    assert page.inner_text("#original-status") == "Fail"
    assert "R-2" in page.inner_text("#original-ledger")
    assert "R-2" not in page.inner_text("#candidate-ledger")
    assert "370 ms" in page.inner_text("#operation")
    first = page.locator('#events [data-handler="original"]').first
    first.press("Enter")
    assert page.get_attribute("#inspector", "data-event") == "1"
    first.press("ArrowRight")
    assert page.get_attribute("#inspector", "data-event") == "2"
    page.click("#expiry")
    assert page.inner_text("#shared-status") == "Fail"
    page.click("#longer")
    assert page.inner_text("#shared-status") == "Pass"
    page.click("#beyond")
    assert page.inner_text("#reconcile-status") == "Fail"
    assert "R-2" in page.inner_text("#candidate-ledger")
    changed = bundle._read(DEMO.with_suffix(".json"))
    changed["result"]["events"][0]["detail"] = "<img src=x>"
    for payload in (bundle.canonical(changed), b"{}", b"x" * 262145):
        page.set_input_files("#file", {"name": "bad.json", "mimeType": "application/json", "buffer": payload})
        pw.expect(page.locator("#import-note")).to_contain_text("rejected")
        assert page.input_value("#arrival") == "560"
        assert page.locator("main img").count() == 0
    page.set_input_files("#file", DEMO.with_suffix(".json"))
    pw.expect(page.locator("#import-note")).to_contain_text("Matched")
    assert page.input_value("#handler") == "original"
    assert page.input_value("#arrival") == "370"


@pytest.mark.parametrize("width", [320, 390, 768, 1024, 1360])
def test_mobile_and_desktop(page, width):
    page.set_viewport_size({"width": width, "height": 860})
    assert page.locator("header img.logo").evaluate("img => img.naturalWidth > 0")
    for control in ("#shared", "#beyond", "#reset"):
        page.click(control)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        pw.expect(page.locator("#inspector")).to_be_visible()


def test_pending_file_read_cannot_overwrite_a_newer_choice(page):
    page.evaluate("""() => {
        const read = File.prototype.arrayBuffer;
        File.prototype.arrayBuffer = function() {
            return new Promise(resolve => { window.finishRead = () => resolve(read.call(this)); });
        };
    }""")
    page.set_input_files("#file", DEMO.with_suffix(".json"))
    page.wait_for_function("typeof window.finishRead === 'function'")
    page.click("#beyond")
    page.evaluate("window.finishRead()")
    pw.expect(page.locator("#import-note")).to_contain_text("Selection changed")
    assert page.input_value("#arrival") == "560"
    assert page.input_value("#handler") == "reconcile"
    pw.expect(page.locator("#open")).to_be_enabled()


def test_selected_run_matches_inspector_and_export(page):
    for handler in ("original", "shared", "reconcile", "original"):
        page.press("#" + handler, "Enter")
        assert page.locator(".strategies [aria-pressed=true]").get_attribute("id") == handler
        assert page.get_attribute("#inspector", "data-handler") == handler
        assert page.input_value("#handler") == handler
        assert handler.title() in page.get_attribute("#export", "aria-label")
