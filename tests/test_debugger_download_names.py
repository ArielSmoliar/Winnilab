"""Match the debugger download name to the selected scenario."""
import os
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")
ROOT = Path(__file__).resolve().parents[1]


# Regression: ISSUE-004 — Match the debugger download name to the selected scenario.
# Found by /qa on 2026-12-25
# Report: .gstack/qa-reports/qa-report-winnilab-ariel-smoliar-chatgpt-site-2026-12-25.md
def test_download_names_and_artifacts():
    with pw.sync_playwright() as client:
        browser = client.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        page = browser.new_page(offline=True)
        page.goto((ROOT / "docs/demos/m24-debugger.html").as_uri())
        for mode in ("mail", "camera"):
            if mode == "camera":
                page.get_by_text("Grok Bot checkout", exact=True).click()
            button = page.get_by_role("button", name=f"Download {mode}")
            pw.expect(button).to_contain_text(f"Download {mode}")
            if mode == "mail":
                assert "day 12" in button.get_attribute("aria-label")
            with page.expect_download() as download:
                button.press("Enter")
            assert download.value.suggested_filename == mode + ".json"
        browser.close()
