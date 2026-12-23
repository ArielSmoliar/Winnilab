"""Check the standalone replay and its downloads without network access."""
import os
from pathlib import Path

import pytest

from labs.notifications.simulate import CASES, DEMO, WINDOWS, compare, verify


def test_browser_replays():
    playwright = pytest.importorskip("playwright.sync_api")
    errors = []
    with playwright.sync_playwright() as client:
        browser = client.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        def open_replay():
            page = browser.new_page()
            page.context.set_offline(True)
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("request", lambda req: errors.append(req.url) if req.url.startswith(("https:", "http:")) else None)
            page.set_default_timeout(5000)
            page.goto(DEMO.as_uri())
            return page

        page = open_replay()
        assert page.input_value("#case") == "crash"
        assert page.input_value("#hours") == "72"
        page.keyboard.press("Tab")
        assert page.locator("#save:focus").count() == 1
        page.press("#start", "Enter")
        assert page.locator("#history .row").count() == 1
        assert page.locator("#insight").is_hidden()
        assert page.locator(".status").all_text_contents() == ["Purchased"] * 2
        page.press("#next", "Space")
        assert page.locator("#history .row").count() == 2
        assert page.locator(".status").all_text_contents() == ["Pending"] * 2
        page.press("#prev", "Enter")
        assert page.locator("#history .row").count() == 1
        page.press("#end", "Enter")
        assert page.locator(".status").all_text_contents() == ["Cancelled", "Active"]
        for index, name in enumerate(CASES):
            # Isolate scenarios so rapid exports do not trip the browser's per-page download limit.
            page.context.close()
            page = open_replay()
            page.select_option("#case", name)
            for i, hours in enumerate(WINDOWS):
                width = (320, 390, 800, 1240)[(index + i) % 4]
                page.set_viewport_size({"width": width, "height": 850})
                page.select_option("#hours", str(hours))
                pair = compare(name, hours)
                expected = [run["status"] for run in pair["runs"]]
                assert page.locator(".status").all_text_contents() == expected
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                assert page.locator(".row > *, .event, .bar").evaluate_all(
                    "els => els.every(e => e.scrollWidth <= e.clientWidth)")
                visible = page.locator(".event").all_text_contents()
                assert all(e["text"] in visible for r in pair["runs"] for e in r["events"])
                if name == "outage" and hours == 40:
                    assert "10 minutes" in page.inner_text("#insight")
                with page.expect_download() as download:
                    page.click("#save")
                assert verify(Path(download.value.path()).read_bytes()) == pair
        browser.close()
    assert not errors
