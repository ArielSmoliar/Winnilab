"""Refund timeline names identify the visible outcome and the correct attempt."""
import os
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")
ROOT = Path(__file__).resolve().parents[1]


# Regression: ISSUE-003 — Refund timeline names identify the visible outcome and the correct attempt.
# Found by /qa on 2026-12-25
# Report: .gstack/qa-reports/qa-report-winnilab-ariel-smoliar-chatgpt-site-2026-12-25.md
def test_refund_attempt_names():
    with pw.sync_playwright() as client:
        browser = client.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        for width in (1280, 375):
            # Resizing a loaded plot replaces its buttons and can interrupt keyboard focus.
            page = browser.new_page(offline=True, viewport={"width": width, "height": 812})
            page.goto((ROOT / "docs/demos/m13.html").as_uri())
            for number, outcome, attempt in [(1, "Timeout · 100 ms", "Original"),
                                             (2, "Success · 110 ms", "Retry")]:
                button = page.get_by_role("button", name=outcome)
                pw.expect(button).to_have_attribute("data-attempt", str(number))
                assert attempt in button.get_attribute("aria-label")
                button.press("Enter")
                pw.expect(button).to_have_attribute("aria-pressed", "true")
            page.close()
        browser.close()
