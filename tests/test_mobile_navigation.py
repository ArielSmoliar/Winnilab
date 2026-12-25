"""Tab enters the open navigation and Escape returns to the menu."""
import os
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")
ROOT = Path(__file__).resolve().parents[1]


# Regression: ISSUE-002 — Tab enters the open navigation and Escape returns to the menu.
# Found by /qa on 2026-12-25
# Report: .gstack/qa-reports/qa-report-winnilab-ariel-smoliar-chatgpt-site-2026-12-25.md
def test_navigation_keyboard_order_across_breakpoint():
    source = ROOT / "site/playground"
    with pw.sync_playwright() as client:
        browser = client.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        page = browser.new_page(offline=True, viewport={"width": 375, "height": 812})
        page.set_content((source / "header.html").read_text(encoding="utf-8") +
                         '<button id="action">Start over</button>')
        page.add_style_tag(path=source / "design.css")
        page.add_script_tag(path=source / "navigation.js")
        toggle = page.locator("#w-toggle")
        first = page.locator("#w-links a").first
        toggle.press("Enter")
        page.keyboard.press("Tab")
        pw.expect(first).to_be_focused()
        page.keyboard.press("Escape")
        pw.expect(toggle).to_be_focused()
        pw.expect(first).to_be_hidden()
        toggle.press("Space")
        page.locator("#w-links a").last.press("Tab")
        pw.expect(page.locator("#action")).to_be_focused()
        pw.expect(first).to_be_hidden()
        page.set_viewport_size({"width": 1200, "height": 800})
        pw.expect(toggle).to_be_hidden()
        page.wait_for_function("document.querySelector('.w-logo + #w-links') !== null")
        page.locator(".w-logo").press("Tab")
        pw.expect(first).to_be_focused()
        browser.close()
