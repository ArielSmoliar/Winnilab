"""Build the offline protocol inspector and verify all reviewed exchanges."""
from argparse import ArgumentParser
from base64 import b64encode
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEMO = ROOT / "docs/demos/m18.html"


def build(data):
    ui = HERE / "ui"
    icon = b64encode((ROOT / "src/winnilab/viewer/winni.png").read_bytes()).decode()
    content = json.dumps(data, separators=(",", ":"), allow_nan=False)
    return ((ui / "index.html").read_text(encoding="utf8")
            .replace("@ICON@", "data:image/png;base64," + icon)
            .replace("@STYLE@", (ui / "style.css").read_text(encoding="utf8"))
            .replace("@JS@", (ui / "app.js").read_text(encoding="utf8"))
            .replace("@DATA@", content.replace("<", r"\u003c")).encode())


def check_browser(data, preview):
    from playwright.sync_api import sync_playwright
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        page = browser.new_page()
        page.context.set_offline(True)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: errors.append(r.url) if r.url.startswith(("http:", "https:")) else None)
        page.set_default_timeout(9000)
        page.goto(DEMO.as_uri())

        def fits():
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            assert page.locator("dialog[open], #content, #events button, #step").evaluate_all(
                "els => els.every(e=>e.scrollWidth<=e.clientWidth)")

        for width in (1360, 975, 780, 390, 320):
            page.set_viewport_size({"width":width, "height":840})
            page.select_option("#scenario", "stale")
            assert page.inner_text("#verdict") == "Fail" and page.inner_text("#total") == "$62"
            assert page.inner_text("#approved") == "$48"
            if preview and width in (1360, 320):
                page.screenshot(path=f"{preview}-{width}.png", full_page=True)
            fits()
            page.press("#compare", "Enter")
            assert page.inner_text("#verdict") == "Pass" and page.inner_text("#approved") == "$62"
            assert page.input_value("#scenario") == "changed"
            for button in ("#ledger", "#details", "#guide"):
                page.click(button)
                fits()
                page.keyboard.press("Escape")
            page.select_option("#scenario", "unsupported")
            assert page.inner_text("#verdict") == "Inconclusive"
            fits()
            page.select_option("#scenario", "withdraw")
            assert page.inner_text("#total") == "$0"
            fits()

        page.set_viewport_size({"width":1360, "height":840})
        for case in data["cases"]:
            page.click(f'[data-case="{case["id"]}"]')
            assert page.inner_text("#verdict") == case["verdict"].title()
            assert page.locator("[data-step]").count() == len(case["events"])
            for i, event in enumerate(case["events"]):
                page.click(f'[data-step="{i}"]')
                assert page.inner_text("#note") == event["note"]
                page.click("#details")
                fields = [json.loads(s) for s in page.locator("#content pre").all_text_contents()]
                assert fields == [event[k] for k in ("request", "response", "ledger")]
                page.click("#close")
            with page.expect_download() as saved:
                page.click("#download")
            assert json.loads(saved.value.path().read_bytes()) == case
        browser.close()
    assert not errors, errors


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--preview")
    args = parser.parse_args()
    data = json.loads(DEMO.with_suffix(".json").read_bytes())
    content = build(data)
    if args.write:
        DEMO.write_bytes(content)
    if DEMO.read_bytes() != content:
        raise SystemExit("Unexpected Poppy Lab demo changes. Review before updating.")
    if args.browser:
        check_browser(data, args.preview)
        print("Poppy Lab verified in five viewports with all exchanges and downloads.")
