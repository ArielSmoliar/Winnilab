"""Check every saved selection, the 15-minute boundary and practice-only downloads."""
import json
import os

from playwright.sync_api import sync_playwright


def check(path, data):
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        page = browser.new_page(reduced_motion="reduce")
        page.set_default_timeout(5000)
        page.context.set_offline(True)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda r: errors.append(r.url) if r.url.startswith(("http:", "https:")) else None)
        page.goto(path.as_uri())
        for width in (1360, 1024, 800, 390, 320):
            page.set_viewport_size({"width": width, "height": 980})
            page.reload()
            assert page.inner_text("#score") == "14/18"
            assert page.locator("header img.logo").evaluate("el => el.naturalWidth > 0")
            for sdk, targets in data["agents"].items():
                page.select_option("#agent", sdk)
                for key, rows in targets.items():
                    page.select_option("#attempt", key)
                    assert page.inner_text("#coverage").startswith("4 of 4" if key == "first" else "0 of 4")
                    for row in rows:
                        page.locator(f'button[data-case="{row["case"]}"]').press("Enter")
                        assert row["digest"] in page.text_content("#detail")
                        assert row["verdict"].capitalize() in page.inner_text("#detail")
                    with page.expect_download() as saved:
                        page.click("#export")
                    evidence = json.loads(saved.value.path().read_bytes())
                    assert evidence == dict(practice=True, agent=sdk, attempt=key, rows=rows,
                                            worlds=data["worlds"], setup=dict(seconds=840, adapter=False, blocked=False))
            page.fill("#seconds", "900")
            assert "Within" in page.inner_text("#setup-status")
            page.fill("#seconds", "901")
            assert "Over" in page.inner_text("#setup-status")
            page.fill("#seconds", "100.5")
            assert page.is_disabled("#export")
            page.fill("#seconds", "800")
            page.check("#adapter")
            assert "adapter" in page.inner_text("#setup-status").lower()
            page.check("#blocked")
            assert "Blocked" in page.inner_text("#setup-status")
            assert page.inner_text("#score") == "14/18"
            page.click("#worlds summary")
            assert data["worlds"]["ninety_days"] in page.inner_text("#worlds")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
            page.click("#reset")
            assert page.input_value("#agent") == "adk" and page.input_value("#attempt") == "first"
            assert page.input_value("#seconds") == "840" and not page.is_checked("#adapter")
        browser.close()
    assert not errors, errors
    print("Verified 20 offline exports, both timing boundaries and five screen widths.")
