"""Real Chromium smoke tests. Install Playwright and Chromium to run locally."""
from contextlib import contextmanager
import os
from pathlib import Path
from threading import Thread

import pytest

from winnilab import booking, bundle, viewer

pw = pytest.importorskip("playwright.sync_api")
expect = pw.expect
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def browser():
    with pw.sync_playwright() as client:
        browser = client.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        yield browser
        browser.close()


@pytest.fixture
def page(browser):
    page = browser.new_page(viewport={"width": 1440, "height": 960}, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    yield page
    page.context.close()
    assert errors == []


@contextmanager
def serving(run, neutral=False):
    with viewer.create_server(run, neutral=neutral) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server.url
        finally:
            server.shutdown()
            thread.join()


def selected(page, event):
    expect(page.locator("#inspector")).to_have_attribute("data-event", str(event))
    expect(page.locator(f'#events [data-event="{event}"]')).to_have_attribute("aria-current", "true")


def scenario():
    return bundle.load_scenario(ROOT / "examples/booking/scenario.json")


def test_generated_run_and_disconnect(page):
    with serving(booking.run(scenario())) as url:
        page.goto(url)
        selected(page, 32)
        expect(page.locator("#held")).to_contain_text("2")
        expect(page.locator("#saved")).to_contain_text("1")
        expect(page.locator("#rooms")).to_contain_text("HH-831")
        expect(page.locator("#rooms")).to_contain_text("HH-832")
        expect(page.locator("#receipt")).to_contain_text("HH-832")
        page.keyboard.press("ArrowLeft")
        selected(page, 31)
        expect(page.locator("#state")).to_contain_text("HH-832")
        page.keyboard.press("ArrowLeft")
        selected(page, 30)
        expect(page.locator("#receipt")).not_to_contain_text("HH-832")
        page.locator('#events [data-event="25"]').click()
        page.locator('#inspector [data-event="5"]').click()
        selected(page, 5)
        page.keyboard.press("Escape")
        expect(page.locator("#empty")).to_be_visible()
        page.keyboard.press("End")
        selected(page, 32)
    page.locator("#prev").click()
    expect(page.locator("#error")).to_be_visible()
    expect(page.locator("#retry")).to_be_visible()


def test_neutral_page_boundaries_and_rapid_input(page):
    data = scenario()
    data["rates_cents"] = [26000] * 204 + [19800]
    run = booking.run(data, label="DO NOT REVEAL")
    with serving(run, neutral=True) as url:
        page.goto(url)
        selected(page, len(run["events"]))
        expect(page.locator("body")).not_to_contain_text("DO NOT REVEAL")
        expect(page.locator("#hint")).not_to_be_visible()
        page.keyboard.press("Home")
        selected(page, 1)
        page.locator("#next-page").click()
        selected(page, 101)
        for key in ["End", "Home", "End", "Home", "ArrowRight", "ArrowRight"]:
            page.keyboard.press(key)
        selected(page, 3)
        page.keyboard.press("End")
        selected(page, len(run["events"]))


def test_literal_label(page):
    label = "<img src=x onerror=alert(1)>"
    with serving(booking.run(scenario(), label=label)) as url:
        page.goto(url)
        expect(page.locator("#label")).to_contain_text(label)
        expect(page.locator("img")).to_have_count(1)
        expect(page.locator("header img.logo")).to_have_attribute("src", "/winni.png")
        expect(page.locator("#label img")).to_have_count(0)
        assert page.locator("header img").evaluate("img => img.naturalWidth > 0")


def test_offline_demo(page):
    page.set_viewport_size({"width": 390, "height": 844})
    page.context.set_offline(True)
    page.goto((ROOT / "docs/demos/m1.html").as_uri())
    logo = page.locator("header img.logo")
    assert logo.evaluate("img => img.naturalWidth > 0")
    assert logo.get_attribute("src").startswith("data:image/png;base64,")
    assert page.locator('link[rel="icon"]').get_attribute("href") == logo.get_attribute("src")
    selected(page, 32)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#prev").click()
    selected(page, 31)
    page.locator("#play").click()
    selected(page, 32)


def test_fork_control_export_reopen_and_reject(page, tmp_path):
    parent = bundle.load_bundle(ROOT / "docs/demos/parent.json")
    with serving(parent) as url:
        page.goto(url)
        selected(page, 33)
        expect(page.locator("#fork")).not_to_be_visible()
        page.locator('#events [data-event="2"]').click()
        expect(page.locator("#inspector")).to_contain_text("recorded")
        for policy, receipt in [("local", "HH-832"), ("shared", "HH-831")]:
            page.locator("#rewind").click()
            selected(page, 6)
            page.locator("#policy").select_option(policy)
            page.locator("#fork").click()
            expect(page.locator("#child")).to_have_attribute("aria-pressed", "true")
            selected(page, 33)
            expect(page.locator("#child")).to_contain_text(receipt)
            expect(page.locator("#rewind")).not_to_be_visible()
            expect(page.locator("#inspector")).to_contain_text("computed")
            page.locator('#events [data-event="2"]').click()
            expect(page.locator("#inspector")).to_contain_text("inherited")
            if policy == "local":
                expect(page.locator("#comparison")).to_contain_text("Identical behavior")
                page.locator("#parent").click()
                selected(page, 33)
        expect(page.locator("#first-change")).to_contain_text("output.key")
        with page.expect_download() as download:
            page.locator("#export").click()
        child = tmp_path / "child.json"
        download.value.save_as(child)
        assert child.read_bytes() == (ROOT / "docs/demos/shared.json").read_bytes()
        page.locator("#first-change button").click()
        selected(page, 6)
        expect(page.locator("#parent")).to_have_attribute("aria-pressed", "true")
    with serving(bundle.load_bundle(child)) as other:
        page.goto(other)
        selected(page, 33)
        expect(page.locator("#receipt")).to_contain_text("HH-831")
        expect(page.locator("#fork")).not_to_be_visible()
    from winnilab import recording
    blocked = booking.run(scenario(), recordings=recording.load(ROOT / "tests/fixtures/confirm-key.json"))
    with serving(blocked) as url:
        page.goto(url)
        page.locator("#rewind").click()
        page.locator("#fork").click()
        expect(page.locator("#action-error")).to_contain_text("request.key")
        expect(page.locator("#comparison")).not_to_be_visible()


def test_offline_comparison_mobile(page):
    page.set_viewport_size({"width": 390, "height": 844})
    page.context.set_offline(True)
    page.goto((ROOT / "docs/demos/m2.html").as_uri())
    page.locator("#rewind").click()
    selected(page, 6)
    page.locator("#fork").click()
    expect(page.locator("#comparison")).to_contain_text("Precomputed")
    expect(page.locator("#child")).to_contain_text("HH-831")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    with page.expect_download() as download:
        page.locator("#export").click()
    assert bundle.load_bundle(download.value.path()) == bundle.load_bundle(ROOT / "docs/demos/shared.json")


@pytest.mark.parametrize("offline", [False, True])
def test_release_handoff(page, tmp_path, offline):
    from contextlib import nullcontext
    from hashlib import sha256
    example = ROOT / "docs/demos"
    session = (nullcontext((example / "m3.html").as_uri()) if offline
               else serving(bundle.load_bundle(example / "release.json")))
    with session as url:
        page.context.set_offline(offline)
        page.goto(url)
        expect(page.locator("#recording")).to_contain_text("Qwen")
        page.locator("#rewind").click()
        page.locator("#fork").click()
        expect(page.locator("#child")).to_have_attribute("aria-pressed", "true")
        with page.expect_download() as download:
            page.locator("#export").click()
        child = tmp_path / "shared.json"
        download.value.save_as(child)
        assert child.read_bytes() == (example / "handoff.json").read_bytes()
        expect(page.locator("#fingerprint")).to_have_text(sha256(child.read_bytes()).hexdigest())
        page.locator("#verify-input").set_input_files(child)
        expect(page.locator("#verification")).to_contain_text("exact match")
        child.write_bytes(child.read_bytes() + b" ")
        page.locator("#verify-input").set_input_files(child)
        expect(page.locator("#verification")).to_contain_text("Mismatch")
        page.locator("#parent").click()
        page.locator("#rewind").click()
        page.locator("#policy").select_option("local")
        page.locator("#fork").click()
        expect(page.locator("#child")).to_have_attribute("aria-pressed", "true")
        expect(page.locator("#verification")).to_have_text("")
