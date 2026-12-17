"""Run the offline UI against the Python simulator, including the exported files."""
import os
from pathlib import Path

import pytest

from winnilab import bundle
from evidence_lab import build, read, verify

pw = pytest.importorskip("playwright.sync_api")
DEMO = Path(__file__).resolve().parents[3] / "docs/demos/m8.html"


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


def download(page, selector, name):
    with page.expect_download() as event:
        page.click(selector)
    assert event.value.suggested_filename == name
    return read(event.value.path())


def upload(data):
    return {"name": "record.json", "mimeType": "application/json",
            "buffer": data if isinstance(data, bytes) else bundle.canonical(data)}


def test_first_failure_keyboard_and_repair(page):
    assert page.inner_text("#reconcile-failed") == "31"
    page.press("#first-failure", "Enter")
    assert page.input_value("#arrival") == "560"
    assert "$96 posted" in page.inner_text("#outcome")
    page.press("#arrival", "ArrowLeft")
    assert page.inner_text("#status") == "Pass"
    page.click("#next")
    assert page.inner_text("#status") == "Fail"
    page.click("#fix")
    assert page.input_value("#deadline") == "450"
    assert page.inner_text("#reconcile-max") == "460 ms"
    assert page.input_value("#arrival") == "560"
    assert page.inner_text("#reconcile-failed") == "0"
    assert "$48 posted" in page.inner_text("#outcome")
    repaired = verify(download(page, "#export", "evidence.json"))
    page.click("#reset")
    page.set_input_files("#file", upload(repaired))
    pw.expect(page.locator("#import-note")).to_contain_text("Verified")
    assert page.input_value("#deadline") == "450"
    assert page.is_disabled("#first-failure")
    page.press("#shared", "Enter")
    page.click("#fix")
    assert page.inner_text("#shared-failed") == "0"
    page.press("#original", "Enter")
    page.click("#fix")
    assert page.get_attribute("#inspector", "data-handler") == "reconcile"


@pytest.mark.parametrize("start,end,ttl,deadline", [
    (350, 590, 150, 400), (350, 590, 5, 400), (350, 590, 150, 430),
    (350, 590, 150, 431), (1, 115, 1, 111), (110, 111, 50, 115),
    (385, 1385, 11, 614), (999999, 1000000, 1, 999992),
])
def test_export_matches_virtual_clock(page, start, end, ttl, deadline):
    for field, value in [("latest", end), ("earliest", start), ("ttl", ttl), ("deadline", deadline)]:
        page.fill("#" + field, str(value))
    data = verify(download(page, "#export", "evidence.json"))
    assert data["settings"] == {"deadline_ms": deadline, "ttl_ms": ttl}
    assert data["report"]["tested"] == end - start + 1
    for handler, row in data["report"]["strategies"].items():
        page.press("#" + handler, "Enter")
        assert page.inner_text(f"#{handler}-failed") == str(row["failed"])
        if row["failed"]:
            page.click("#first-failure")
            assert page.input_value("#arrival") == str(row["first_failure_ms"])
            assert page.inner_text("#status") == "Fail"


@pytest.mark.parametrize("conflict", [True, False])
def test_custom_pair_in_reverse_order(page, conflict):
    caller = download(page, "#caller-file", "caller.json")
    ledger = download(page, "#ledger-file", "ledger.json")
    caller.update(id="another", timeout_ms=450, returned_ms=460)
    ledger["retry"]["at_ms"] = 460
    if not conflict:
        ledger["id"] = caller["id"]
    page.set_input_files("#file", [upload(ledger), upload(caller)])
    pw.expect(page.locator("#import-note")).to_contain_text("Loaded")
    expected = build(caller, ledger, {"ttl_ms": 150, "deadline_ms": 451})
    assert verify(download(page, "#export", "evidence.json")) == expected
    assert page.is_visible("#results") != conflict
    if conflict:
        assert "ledger.id" in page.inner_text("#conflicts")
    else:
        assert page.inner_text("#matched") == "130"


@pytest.mark.parametrize("bad", [b'{"x":1,"x":2}', b'1e1', b'\xff', b' ' * 65537, None])
def test_import_preserves_previous_case(page, bad):
    page.fill("#deadline", "431")
    if bad is None:
        bad = read(DEMO.with_suffix(".json"))
        bad["report"]["matched"] = 240
    page.set_input_files("#file", upload(bad))
    pw.expect(page.locator("#import-note")).to_contain_text("Import rejected")
    assert page.input_value("#deadline") == "431"
    page.fill("#ttl", "0")
    assert page.is_visible("#error") and page.is_disabled("#export")
    assert not page.is_visible("#results")
    page.click("#reset")
    assert verify(download(page, "#export", "evidence.json")) == read(DEMO.with_suffix(".json"))


def test_narrow_screen(page):
    for width in (320, 390, 768, 1024, 1360):
        page.set_viewport_size({"width": width, "height": 900})
        page.click("#first-failure")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
        assert page.is_visible("header img.logo")
        page.click("#reset")


def test_pending_import_cannot_erase_an_edit(page):
    page.evaluate("""() => {
        const read = File.prototype.arrayBuffer;
        File.prototype.arrayBuffer = function() {
            return new Promise(resolve => { window.finishRead = () => resolve(read.call(this)); });
        };
    }""")
    page.set_input_files("#file", DEMO.with_suffix(".json"))
    page.wait_for_function("typeof window.finishRead === 'function'")
    page.fill("#deadline", "431")
    page.evaluate("window.finishRead()")
    pw.expect(page.locator("#import-note")).to_contain_text("Selection changed")
    assert page.input_value("#deadline") == "431"
    assert "Edited policy" in page.inner_text("#source")
    page.fill("#latest", "600")
    assert "Edited arrival window" in page.inner_text("#source")
    page.click("#reset")
    assert "Edited" not in page.inner_text("#source")
