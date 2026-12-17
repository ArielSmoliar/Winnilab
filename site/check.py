"""Smoke-test the built site offline or pass the published root URL."""
from base64 import b64encode
import os
import sys
from pathlib import Path
from urllib.parse import urljoin

from playwright.sync_api import sync_playwright

from lessons import LESSONS

ROOT = Path(__file__).resolve().parents[1] / "dist/site"
url = sys.argv[1] if len(sys.argv) > 1 else ROOT.as_uri() + "/"
errors = []
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
    page = browser.new_page(reduced_motion="reduce")
    page.context.set_offline(url.startswith("file:"))
    page.set_default_timeout(8000)
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("response", lambda r: errors.append((r.status, r.url)) if r.status >= 400 else None)

    def visit(path):
        page.goto(urljoin(url, path))
        assert page.title(), path
        assert page.evaluate("Array.from(document.images).every(i => !i.complete || i.naturalWidth > 0)"), path

    def fits():
        # The debugger redraws its chart after ResizeObserver fires.
        page.wait_for_function("document.documentElement.scrollWidth <= innerWidth", timeout=2500)

    for width in (1360, 390, 320, 820, 1024):
        page.set_viewport_size({"width": width, "height": 920})
        visit("index.html")
        fits()
        assert page.locator(".row").count() == len(LESSONS)
        assert page.locator('.latest a[href="demos/m9.html"]').first.is_visible()
        assert page.locator('.latest a[href="bring.html"]').is_visible()
        assert page.locator('.install a[href$="/tree/main/labs"]').is_visible()
        if os.getenv("PREVIEW") and width in (1360, 390):
            page.screenshot(path=f"{os.environ['PREVIEW']}-{width}.png")
        page.locator('[aria-controls="run1"]').press("Enter")
        assert page.locator(".count:visible").inner_text() == "1"
        assert page.inner_text("#room-count") == "One room."
        page.locator('[aria-controls="run0"]').click()
        assert page.inner_text("#room-count") == "Two rooms."
        assert page.locator(".count:visible").inner_text() == "2"
        page.locator(".trace summary").press("Space")
        assert page.locator(".trace ol").is_visible()
        if width in (1360, 320):
            for slug, _, _, _, file, guide, *_ in LESSONS:
                visit(slug + ".html")
                assert page.locator(".primary").get_attribute("href") == "demos/" + file
                assert page.locator(".guide-links a").first.get_attribute("href").endswith(
                    f"/blob/main/docs/tutorials/{guide}.md")
                assert (ROOT.parents[1] / "docs/tutorials" / f"{guide}.md").is_file()
                page.locator("summary").click()
                assert page.locator("details p").is_visible()
                assert page.locator(".steps li").count() == 3
                fits()
    visit("demos/retry.html")
    for crash in ("after", "before", "none"):
        for policy in ("local", "shared"):
            for check in ("full", "receipt"):
                for field, value in (("crash", crash), ("policy", policy), ("check", check)):
                    page.select_option(f"select[name={field}]", value)
                duplicate = (crash, policy) == ("after", "local")
                failed = duplicate and check == "full"
                assert ("failed" in page.inner_text("#verdict")) == failed
                assert ("2 rooms" in page.inner_text("#summary")) == duplicate
    png = ROOT.parents[1] / "src/winnilab/viewer/winni.png"
    expected = "data:image/png;base64," + b64encode(png.read_bytes()).decode("ascii")
    for name in ("m1", "m2", "m3", "m4", "m5", "m6", "m6-matrix", "m6-study", "m7", "m8", "m9"):
        visit(f"demos/{name}.html")
        logo = page.locator("header img.logo")
        assert logo.get_attribute("src") == expected, name
        assert page.locator('link[rel="icon"]').get_attribute("href") == expected, name
        for width in (390, 1360):
            page.set_viewport_size({"width": width, "height": 900})
            fits()
            assert logo.is_visible() and logo.evaluate("img => img.naturalWidth > 0"), name
        if name == "m7":
            page.click("#beyond")
            assert page.inner_text("#reconcile-status") == "Fail"
            page.click("#longer")
            assert page.inner_text("#shared-status") == "Pass"
        if name == "m8":
            page.click("#first-failure")
            assert page.input_value("#arrival") == "560" and page.inner_text("#status") == "Fail"
            page.click("#fix")
            assert page.inner_text("#reconcile-failed") == "0"
            assert page.inner_text("#status") == "Pass"
        if name == "m9":
            assert "$396" in page.inner_text("#outcomes") and "Reuse" in page.inner_text("#detail")
            page.click("#prev")
            assert "Retry" in page.inner_text("#detail")
            page.click("#jump")
            assert "Reuse" in page.inner_text("#detail")
            page.click("#muse")
            assert "Day 15" in page.inner_text("#detail") and "Ask" in page.inner_text("#detail")
            for sdk in ("adk", "anthropic", "openai"):
                page.click("#" + sdk)
                page.select_option("#fault", "Late arrival")
                assert "Fail" in page.inner_text("#outcomes")
                page.get_by_label("Exactly one booking").uncheck()
                assert "Fail" not in page.inner_text("#outcomes")
                page.click("#all")
                assert "Fail" in page.inner_text("#outcomes")
                page.click("#connect")
                assert f"bring[{sdk}]" in page.inner_text("#command")
                page.keyboard.press("Escape")
            page.click("#poppy")
            with page.expect_download() as info:
                page.click("#export")
            assert info.value.path().read_bytes() == (ROOT / "demos/m9.json").read_bytes()
    browser.close()
assert not errors, errors
print("Passed: 5 viewport sizes, 11 tutorials, 12 retry checks, 11 standalone demo pages")
