"""The served lab and the saved HTML should export independently verifiable traces."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import os
from pathlib import Path
from threading import Thread

import pytest

pw = pytest.importorskip("playwright.sync_api")
from winnilab_lab.adapter import execute
from winnilab_lab.cli import verify
from winnilab_lab.server import Lab

expect = pw.expect
DEMO = Path(__file__).resolve().parents[3] / "docs/demos/m4.html"


@pytest.fixture(scope="module")
def browser():
    with pw.sync_playwright() as client:
        instance = client.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        yield instance
        instance.close()


@pytest.fixture
def page(browser):
    tab = browser.new_page(viewport={"width": 1360, "height": 850})
    errors = []
    tab.on("pageerror", lambda error: errors.append(str(error)))
    yield tab
    tab.context.close()
    assert errors == []


@contextmanager
def serving():
    with Lab(execute, port=0) as lab:
        thread = Thread(target=lab.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        try:
            yield lab.url
        finally:
            lab.shutdown()
            thread.join()


def check_download(page, tmp_path, service, policy):
    with page.expect_download() as download:
        page.locator("#export").click()
    path = tmp_path / "trace.json"
    download.value.save_as(path)
    # ADK creates its own event loop. Keep it off Playwright's active loop.
    with ThreadPoolExecutor(max_workers=1) as worker:
        result = worker.submit(verify, path, execute).result(timeout=30)
    assert (result["service"], result["policy"], result["fault"]) == (service, policy, "after")
    expect(page.locator("#digest")).to_have_text(result["digest"])
    return result


def test_live_comparison_and_disconnect(page, tmp_path):
    with serving() as url:
        page.goto(url)
        expect(page.locator("#mode")).to_contain_text("Live Google ADK")
        expect(page.locator("#status")).to_have_text("Fail")
        expect(page.locator("#ledger")).to_contain_text("2A")
        expect(page.locator("#ledger")).to_contain_text("2B")
        expect(page.locator("#receipt")).to_have_text("2B")
        expect(page.locator("#operation")).to_have_text("response.drop")
        page.keyboard.press("ArrowUp")
        expect(page.locator("#detail")).to_contain_text("2A")
        page.keyboard.press("End")
        expect(page.locator("#operation")).to_have_text("receipt.save")
        page.locator('#events [data-event="1"]').click()
        expect(page.locator("#operation")).to_have_text("reserve.call")

        page.locator("#compare").click()
        expect(page.locator("#case-local")).to_contain_text("Fail")
        expect(page.locator("#case-shared")).to_contain_text("Pass")
        page.locator("#case-shared").click()
        expect(page.locator("#held")).to_have_text("1")
        expect(page.locator("#receipt")).to_have_text("2A")
        expect(page.locator("#events")).to_contain_text("reuse")
        verified = check_download(page, tmp_path, "ferry", "shared")
        assert verified["status"] == "pass" and verified["calls"] == 2
    page.locator("#run").click()
    expect(page.locator("#error")).to_be_visible()
    expect(page.locator("#results")).to_be_hidden()
    expect(page.locator("#export")).to_be_disabled()


def test_saved_workshop_on_phone(page, tmp_path):
    page.set_viewport_size({"width": 390, "height": 844})
    page.context.set_offline(True)
    page.goto(DEMO.as_uri())
    expect(page.locator("#mode")).to_contain_text("Precomputed")
    page.locator("#workshop").click()
    expect(page.locator("#ledger")).to_contain_text("W-01")
    expect(page.locator("#events")).to_contain_text("unavailable")
    expect(page.locator("#receipt")).to_have_text("None")
    failed = check_download(page, tmp_path, "workshop", "local")
    assert failed["status"] == "fail" and failed["receipt"] is None

    page.locator("#compare").click()
    page.locator("#case-shared").click()
    expect(page.locator("#receipt")).to_have_text("W-01")
    expect(page.locator("#status")).to_have_text("Pass")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#close").click()
    page.locator("#policy").select_option("local")
    page.locator("#fault").select_option("before")
    expect(page.locator("#operation")).to_have_text("request.drop")
    expect(page.locator("#attempts")).to_have_text("2")
    expect(page.locator("#calls")).to_have_text("1")
    page.locator("#fault").select_option("none")
    expect(page.locator("#attempts")).to_have_text("1")
    expect(page.locator("#status")).to_have_text("Pass")
