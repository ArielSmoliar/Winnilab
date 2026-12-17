"""Check the served experiment and the saved demo against the Python replay path."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
from threading import Thread

import pytest

pw = pytest.importorskip("playwright.sync_api")
from winnilab_studio.experiment import replay
from winnilab_studio.server import Studio

expect = pw.expect
DEMO = Path(__file__).resolve().parents[3] / "docs/demos/m5.html"


@pytest.fixture(scope="module")
def browser():
    with pw.sync_playwright() as client:
        instance = client.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        yield instance
        instance.close()


@pytest.fixture
def page(browser):
    tab = browser.new_page(viewport={"width": 1360, "height": 850}, reduced_motion="reduce")
    errors = []
    tab.on("pageerror", lambda error: errors.append(str(error)))
    yield tab
    tab.context.close()
    assert not errors


@contextmanager
def serving():
    with Studio(port=0) as lab:
        thread = Thread(target=lab.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        try:
            yield lab.url
        finally:
            lab.shutdown()
            thread.join()


def download_and_replay(page, tmp_path):
    with page.expect_download() as download:
        page.locator("#export").click()
    path = tmp_path / "regression.json"
    download.value.save_as(path)
    run = replay(path)
    assert json.loads(path.read_bytes()) == run
    expect(page.locator("#status")).to_have_text(run["status"].title())
    expect(page.locator("#service")).to_have_value(run["service"])
    expect(page.locator("#policy")).to_have_value(run["policy"])
    expect(page.locator("#fault")).to_have_value(run["fault"])
    expect(page.locator("#events [data-event]")).to_have_count(len(run["events"]))
    return run


def reopen_export(page, tmp_path, run, message):
    expect(page.locator("#open")).to_be_enabled()
    page.locator("#file").set_input_files(tmp_path / "regression.json")
    note = page.locator("#import-note")
    expect(note).to_contain_text(message)
    expect(note).to_contain_text(run["digest"][:12])
    expect(page.locator("#policy")).to_have_value(run["policy"])
    expect(page.locator("#fault")).to_have_value(run["fault"])
    selection(page, run["delay"], run["ttl"])
    changed = {**run, "receipt": "edited"}
    page.locator("#file").set_input_files({
        "name": "changed.json", "mimeType": "application/json",
        "buffer": json.dumps(changed, sort_keys=True, separators=(",", ":")).encode(),
    })
    expect(note).to_contain_text("Case rejected")
    expect(note).not_to_contain_text(run["digest"][:12])


def selection(page, delay, ttl):
    expect(page.locator("#selected")).to_have_attribute("data-delay", str(delay))
    expect(page.locator("#selected")).to_have_attribute("data-ttl", str(ttl))
    expect(page.locator(
        f'#matrix [data-delay="{delay}"][data-ttl="{ttl}"]'
    )).to_have_attribute("aria-pressed", "true")


def test_live_expiry_boundary_and_comparison(page, tmp_path):
    with serving() as url:
        page.goto(url)
        expect(page.locator("#results")).to_be_visible(timeout=30000)
        expect(page.locator("#mode")).to_contain_text("Local")
        for policy, count in (("local", 76), ("shared", 104), ("reconcile", 124)):
            row = page.locator(f'#comparison [data-policy="{policy}"]')
            expect(row).to_contain_text(f"{count} / 128")
        expect(page.locator("#policy")).to_have_value("shared")
        expect(page.locator("#fault")).to_have_value("reply")
        selection(page, 0, 100)
        expect(page.locator("#status")).to_have_text("Fail")
        expect(page.locator("#ledger")).to_contain_text("2A")
        expect(page.locator("#ledger")).to_contain_text("2B")
        expect(page.locator("#events")).to_contain_text("cache.expired")

        # At age 100 ms the key expires for TTL 100 but survives for TTL 150.
        page.locator('#matrix [data-delay="0"][data-ttl="150"]').click()
        selection(page, 0, 150)
        expect(page.locator("#status")).to_have_text("Pass")
        expect(page.locator("#events")).to_contain_text("cache.hit")
        page.keyboard.press("ArrowRight")
        selection(page, 50, 150)
        expect(page.locator("#status")).to_have_text("Fail")
        page.keyboard.press("ArrowLeft")
        selection(page, 0, 150)
        page.locator('#comparison [data-policy="local"]').click()
        selection(page, 0, 150)
        expect(page.locator("#status")).to_have_text("Fail")
        page.locator('#comparison [data-policy="reconcile"]').click()
        selection(page, 0, 150)
        expect(page.locator("#events")).to_contain_text("lookup.hit")
        expect(page.locator("#receipt")).to_contain_text("2A")
        verified = download_and_replay(page, tmp_path)
        assert (verified["delay"], verified["ttl"], verified["held"]) == (0, 150, 1)
        assert verified["policy"] == "reconcile" and verified["status"] == "pass"
        page.locator("#policy").select_option("local")
        reopen_export(page, tmp_path, verified, "Reproduced in a fresh sweep")

    page.locator("#run").click()
    expect(page.locator("#error")).to_be_visible()
    expect(page.locator("#results")).to_be_hidden()
    expect(page.locator("#retry")).to_be_visible()


def test_offline_search_and_replay_on_phone(page, tmp_path):
    page.set_viewport_size({"width": 390, "height": 844})
    page.context.set_offline(True)
    page.goto(DEMO.as_uri())
    expect(page.locator("#mode")).to_contain_text("Precomputed")
    expect(page.locator("#results")).to_be_visible()
    page.locator("#policy").select_option("reconcile")
    page.locator("#find").click()
    expect(page.locator("#minimum")).to_be_visible()
    expect(page.locator("#service")).to_have_value("ferry")
    expect(page.locator("#fault")).to_have_value("late")
    selection(page, 0, 150)
    page.locator("#original").click()
    selection(page, 50, 100)
    page.locator("#reduced").click()
    selection(page, 0, 150)
    expect(page.locator("#status")).to_have_text("Fail")
    expect(page.locator("#receipt")).to_contain_text("2A")
    expect(page.locator("#ledger")).to_contain_text("2B")
    expect(page.locator("#events")).to_contain_text("request.late")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator('#events [data-event="5"]').click()
    expect(page.locator("#inspector")).to_have_attribute("data-event", "5")
    expect(page.locator("#inspector")).to_contain_text("lookup.miss")
    page.keyboard.press("ArrowDown")
    expect(page.locator("#inspector")).to_have_attribute("data-event", "6")
    page.keyboard.press("Home")
    expect(page.locator("#inspector")).to_have_attribute("data-event", "1")
    page.keyboard.press("End")
    expect(page.locator("#inspector")).to_have_attribute("data-event", "12")
    verified = download_and_replay(page, tmp_path)
    assert (verified["policy"], verified["fault"], verified["delay"], verified["ttl"]) == (
        "reconcile", "late", 0, 150)
    assert verified["failure"] == "duplicate" and verified["receipt"] == "2A"
    assert [entry["id"] for entry in verified["ledger"]] == ["2A", "2B"]
    assert [e["at_ms"] for e in verified["events"] if e["operation"] == "commit"] == [130, 370]
    page.locator("#policy").select_option("local")
    reopen_export(page, tmp_path, verified, "Matched the saved trace")


def test_live_dirty_setup_and_search_outside_selected_timings(page, tmp_path):
    with serving() as url:
        page.goto(url)
        expect(page.locator("#results")).to_be_visible(timeout=30000)
        page.locator('#builder input[name="services"][value="ferry"]').uncheck()
        expect(page.locator("#dirty")).to_be_visible()
        expect(page.locator("#results")).to_be_hidden()
        expect(page.locator("#export")).to_be_disabled()
        expect(page.locator("#find")).to_be_disabled()
        # Only the workshop remains. Exclude zero delay so the minimized case
        # must be retrieved outside the chosen experiment.
        page.locator('#builder label:has(input[name="delays"][value="0"])').click()
        page.locator("#run").click()
        expect(page.locator("#results")).to_be_visible()
        expect(page.locator("#dirty")).to_be_hidden()
        expect(page.locator("#service")).to_have_value("workshop")
        expect(page.locator("#matrix [data-delay]")).to_have_count(12)
        page.locator("#policy").select_option("shared")
        page.locator("#find").click()
        expect(page.locator("#minimum")).to_be_visible()
        expect(page.locator("#fault")).to_have_value("reply")
        expect(page.locator("#selected")).to_have_attribute("data-delay", "0")
        expect(page.locator("#selected")).to_have_attribute("data-ttl", "100")
        expect(page.locator("#ledger")).to_contain_text("W-01")
        verified = download_and_replay(page, tmp_path)
        assert verified["service"] == "workshop" and verified["failure"] == "missing_receipt"
        assert verified["receipt"] is None and verified["held"] == 1
        assert verified["delay"] == 0 and verified["ttl"] == 100
        expect(page.locator("#scope")).to_contain_text("outside")
        expect(page.locator('#comparison [data-policy="shared"]')).to_contain_text("40 / 48")
        page.locator("#close").click()
        selection(page, 350, 100)
        page.locator("#policy").select_option("reconcile")
        page.locator("#find").click()
        expect(page.locator("#finding")).to_contain_text("No failure")
        expect(page.locator("#variants")).to_be_hidden()
        page.get_by_role("button", name="Reset", exact=True).click()
        expect(page.locator("#dirty")).to_be_visible()
        expect(page.locator('#builder input[name="services"][value="ferry"]')).to_be_checked()
        expect(page.locator('#builder input[name="delays"][value="0"]')).to_be_checked()
