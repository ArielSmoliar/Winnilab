"""Keep tutorial results aligned with the restored search."""
import os
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")
ROOT = Path(__file__).resolve().parents[1]


# Regression: ISSUE-005 — Keep tutorial results aligned with the restored search.
# Found by /qa on 2026-12-25
# Report: .gstack/qa-reports/qa-report-winnilab-ariel-smoliar-chatgpt-site-2026-12-25.md
def test_back_preserves_tutorial_results(tmp_path):
    source = ROOT / "site/playground"
    links = ''.join(f'<a href="lesson.html"><span>Lesson {n}</span></a>' for n in range(8))
    home = (source / "home.html").read_text(encoding="utf-8")
    (tmp_path / "index.html").write_text(
        home.replace("{{results}}", "{}").replace("{{lessons}}", links)
        .replace("{{header}}", (source / "header.html").read_text(encoding="utf-8")),
        encoding="utf-8")
    for filename in ("home.js", "navigation.js"):
        (tmp_path / filename).write_bytes((source / filename).read_bytes())
    (tmp_path / "lesson.html").write_text("<h1>Lesson</h1>", encoding="utf-8")
    with pw.sync_playwright() as client:
        browser = client.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        page = browser.new_page(offline=True)
        page.goto((tmp_path / "index.html").as_uri())
        page.fill(".search input", "Lesson 7")
        results = page.locator("#lessons a:visible")
        results.click()
        page.go_back()
        pw.expect(page.locator(".search input")).to_have_value("Lesson 7")
        pw.expect(results).to_have_text(["Lesson 7"])
        page.fill(".search input", "")
        pw.expect(results).to_have_count(6)
        browser.close()
