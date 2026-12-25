"""Expose the visible event and timestamp in Agent Connect."""
import os
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")
ROOT = Path(__file__).resolve().parents[1]


# Regression: ISSUE-006 — Expose the visible event and timestamp in Agent Connect.
# Found by /qa on 2026-12-25
# Report: .gstack/qa-reports/qa-report-winnilab-ariel-smoliar-chatgpt-site-2026-12-25.md
def test_connect_event_names():
    with pw.sync_playwright() as client:
        browser = client.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        page = browser.new_page(offline=True)
        page.goto((ROOT / "docs/demos/m11.html").as_uri())
        events = page.locator("#trace button")
        seen = set()
        for sdk in page.locator("[data-sdk]").all():
            sdk.click()
            for case in page.locator("[data-test]").all():
                case.click()
                for policy in page.locator("[data-policy]").all():
                    policy.click()
                    assert events.count() > 0
                    for event in events.all():
                        name = " ".join(event.inner_text().split())
                        assert event.get_attribute("aria-label").startswith(name + ", ")
                        seen.add(event.locator("em").inner_text())
        assert {"Fault", "Timeout", "Retry", "Reply"} <= seen
        browser.close()
