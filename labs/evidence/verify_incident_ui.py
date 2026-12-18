"""Verify the portable incident demo and optionally exercise its offline UI."""
import argparse
import json
import os

from incident_ui.build import DEMO, REPORTS, build


def browser_checks():
    from playwright.sync_api import sync_playwright

    reports = json.loads(REPORTS.read_text(encoding="utf-8"))
    handoff = json.loads((DEMO.parent / "m13-handoff.json").read_text(encoding="utf-8"))
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        page = browser.new_page()
        page.context.set_offline(True)
        page.set_default_timeout(4000)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda req: errors.append("External request")
                if req.url.startswith(("http:", "https:")) else None)
        page.goto(DEMO.as_uri())

        def fits():
            page.wait_for_function("document.documentElement.scrollWidth <= innerWidth")
            assert page.locator("dialog[open]").evaluate_all(
                "list=>list.every(el => el.scrollWidth<=el.clientWidth)")

        def download(button):
            with page.expect_download() as pending:
                page.click(button)
            return json.loads(pending.value.path().read_text(encoding="utf-8"))

        def upload(text):
            page.set_input_files("#file", {"name": "private.json", "mimeType": "application/json",
                                           "buffer": text.encode("utf-8")})

        for width in (1300, 1040, 800, 390, 320):
            page.set_viewport_size({"width": width, "height": 850})
            page.click("[data-case=duplicate]")
            fits()
            assert "460 ms" in page.inner_text("#inspect")
            page.click("[data-commit='0']")
            assert "110 ms" in page.inner_text("#inspect")
            assert page.get_attribute("[data-attempt='2']", "aria-pressed") == "true"
            page.locator("[data-attempt='1']").press("Enter")
            assert page.get_attribute("[data-commit='1']", "aria-pressed") == "true"
            page.click("#fix")
            fits()
            assert "failure" in page.inner_text("#fix-result")
            for ms, expected in ((399, "$96"), (400, "$96"), (401, "$48")):
                page.click(f"[data-deadline='{ms}']")
                assert expected in page.inner_text("#fix-result")
            if width == 320:
                assert download("#sample") == handoff
            page.keyboard.press("Escape")
            page.click("#guide")
            fits()
            page.click("#close")

        for key, data in reports.items():
            page.click(f"[data-case={key}]")
            assert page.locator("[data-commit]").count() == len(data["commits"])
            assert page.locator("#fix").is_visible() == (key == "duplicate")
            assert page.inner_text("#verdict").lower().startswith(data["verdict"])
            assert download("#download") == data
            fits()
            upload(json.dumps(data))
            page.get_by_text("Imported report", exact=False).wait_for()
            assert page.is_disabled("#download") and not page.locator("#fix").is_visible()
            assert not page.locator("#error").is_visible()
            fits()

        report = reports["duplicate"]
        for invalid in (
            json.dumps(dict(report, note="PRIVATE")),
            json.dumps(dict(report, issues=["PRIVATE"])),
            json.dumps(dict(report, commits=[dict(report["commits"][0], receipt="<img>PRIVATE")])),
            json.dumps(dict(report, verdict="single")),
            '{"format":"PRIVATE",' + json.dumps(report)[1:],
            '{"secret":"PRIVATE"}', " " * 65537, "{",
        ):
            page.click("[data-case=missing]")
            upload(invalid)
            page.locator("#error").wait_for()
            assert "PRIVATE" not in page.inner_text("body")
            assert "Inconclusive" in page.inner_text("#verdict")
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Refresh reviewed demo")
    parser.add_argument("--browser", action="store_true", help="Run browser interaction checks")
    args = parser.parse_args()
    payload = build().encode("utf-8")
    if args.write:
        DEMO.write_bytes(payload)
    elif DEMO.read_bytes() != payload:
        raise SystemExit("Review changes before using --write to update m13.html")
    print("Verified portable incident demo.")
    if args.browser:
        browser_checks()
        print("Five widths and all evidence sets, exports, deadlines and report imports passed.")
