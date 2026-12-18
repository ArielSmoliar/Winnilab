"""Check saved Living Worlds runs. Use --browser for optional Chromium interaction tests."""
import argparse
import json
import os

from bring.world import run
from world_demo.build import DEMO, build, build_data


def check_browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        page = browser.new_page()
        page.set_default_timeout(3500)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(DEMO.as_uri())
        for width in (1300, 1040, 800, 390, 320):
            page.set_viewport_size({"width": width, "height": 850})
            assert page.evaluate("document.documentElement.scrollWidth") <= width
            assert page.inner_text("#headline") == "A $420 charge after approval was withdrawn"
            assert "Withdrawn" in page.inner_text("#truth")
            assert page.locator("#events").get_by_text("Revoked").is_visible()
            page.click("#rewind")
            assert "Day 8" in page.inner_text("#eventTitle")
            page.press("#chart", "ArrowLeft")
            assert "Day 7" in page.inner_text("#when")
            page.click("#incident")
            assert "Day 24" in page.inner_text("#when")
            page.click("#compare")
            assert "day 5" in page.inner_text("#outcome")
            page.get_by_role("button", name="View Ask first").click()
            assert "fresh approval" in page.inner_text("#headline")
            page.click("#compare")
            page.click("[data-start=fresh]")
            page.get_by_role("button", name="View Verify").click()
            assert "skipped" in page.inner_text("#headline")
            assert "From day 1" in page.inner_text("#policy")
            page.click("[data-days='90']")
            page.click("[data-seed='73']")
            if width > 1020:
                page.click("[data-person=leo]")
            else:
                page.select_option("#mobilePerson", "leo")
            assert "Leo Park" in page.inner_text("#context")
            page.press("#chart", "End")
            assert "Day 90" in page.inner_text("#when")
            page.reload()
        page.click("#build")
        assert page.locator("select[name=persona] option").count() == 10
        page.select_option("select[name=persona]", "ivy")
        page.click("#describe summary")
        sentence = "Budget $780, limit $200, prefer mornings, prioritize work."
        page.fill("#sentence", sentence + " Also allow travel.")
        page.click("#apply")
        assert page.is_disabled("#download")
        assert page.input_value("input[name=budget]") == "350"
        page.fill("#sentence", sentence)
        page.click("#apply")
        assert page.is_enabled("#download")
        assert page.input_value("input[name=budget]") == "780"
        page.uncheck("input[name=lost_alert]")
        with page.expect_download() as download:
            page.click("#download")
        config = json.loads(download.value.path().read_text())
        assert config["persona"] == "ivy" and not config["lost_alert"]
        assert config["profile"] == dict(budget=780, limit=200, preference="morning", priority="work")
        assert run(**config)["profile"]["budget"] == 780
        browser.close()
        assert not errors, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Refresh the saved HTML")
    parser.add_argument("--browser", action="store_true", help="Exercise the UI with Playwright")
    args = parser.parse_args()
    data = build_data()
    sample = data["worlds"]["maya-42-30"]
    assert sample["cached"]["metrics"]["unauthorized"] == 1
    for policy in ("verify", "ask"):
        assert sample["fork"][policy]["metrics"]["unauthorized"] == 0
        assert sample["fork"][policy]["metrics"]["conflicts"] == 1
        assert sample["fresh"][policy]["metrics"]["conflicts"] == 0
    payload = build(data).encode()
    if args.write:
        DEMO.write_bytes(payload)
    elif DEMO.read_bytes() != payload:
        raise SystemExit("m122.html differs from the saved cases. Review before using --write.")
    print("Verified 12 worlds with a baseline, two checkpoint forks and two fresh comparisons each.")
    if args.browser:
        check_browser()
        print("Verified the offline timeline, inspector, policy comparisons and world builder.")


if __name__ == "__main__":
    main()
