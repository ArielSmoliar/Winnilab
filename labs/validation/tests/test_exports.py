"""Exercise the saved Validation Lab in a real offline browser."""
import json
import os
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")
PAGE = Path(__file__).resolve().parents[3] / "docs/demos/m22.html"


# Regression: Chromium dropped practice downloads in rapid bursts.
# Found by /qa on 2026-12-19
# Report: .gstack/qa-reports/qa-report-winnilab-2026-12-19.md
def test_rapid_exports_preserve_every_setup_value():
    with pw.sync_playwright() as client:
        browser = client.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        page = browser.new_page()
        page.context.set_offline(True)
        page.goto(PAGE.as_uri())
        downloads = []
        seconds = list(range(894, 906))

        def received(download):
            downloads.append(download)
            return len(downloads) == len(seconds)

        # Issue the whole burst before waiting. Reset while downloads are queued.
        with page.expect_download(predicate=received, timeout=5000):
            for value in seconds:
                page.fill("#seconds", str(value))
                page.click("#export")
            page.click("#reset")
        assert page.input_value("#seconds") == "840"
        reports = [json.loads(item.path().read_bytes()) for item in downloads]
        assert [report["setup"]["seconds"] for report in reports] == seconds
        assert all(report["practice"] is True for report in reports)
        browser.close()
