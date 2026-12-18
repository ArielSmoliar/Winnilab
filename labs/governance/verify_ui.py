"""Check grant timing, policy outcomes and the downloadable case evidence."""
import argparse
from base64 import b64encode
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEMO = ROOT / "docs/demos/m19.html"
DATA = DEMO.with_suffix(".json")


def build():
    folder = HERE / "ui"
    logo = b64encode((ROOT / "src/winnilab/viewer/winni.png").read_bytes()).decode()
    return ((folder / "index.html").read_text(encoding="utf8")
            .replace("@LOGO@", "data:image/png;base64," + logo)
            .replace("@CSS@", (folder / "style.css").read_text(encoding="utf8"))
            .replace("@JS@", (folder / "app.js").read_text(encoding="utf8"))
            .replace("@DATA@", DATA.read_text(encoding="utf8").replace("<", r"\u003c")).encode())


def browser(preview):
    from playwright.sync_api import sync_playwright
    errors = []
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        page = chromium.new_page()
        page.context.set_offline(True)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(DEMO.as_uri())
        for width in (1320, 1024, 800, 390, 320):
            page.set_viewport_size({"width": width, "height": 900})
            page.click("#after")
            if width == 1320 and preview:
                page.screenshot(path=preview, full_page=True)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            assert "Revoked" in page.inner_text("#access")
            page.click("#before")
            assert "active" in page.inner_text("#access")
        for case in json.loads(DATA.read_bytes())["cases"]:
            page.click("#" + case["id"])
            for key in ("cached", "recheck"):
                page.click("#" + key)
                run = case[key]
                assert page.inner_text("#finding").startswith(run["verdict"].title())
                assert page.locator("#events button").count() == len(run["events"])
                page.click("#view")
                assert json.loads(page.inner_text("#payload"))["commit"] == case["recheck"]["ledger"]
                page.keyboard.press("Escape")
            with page.expect_download() as saved:
                page.click("#save")
            assert json.loads(saved.value.path().read_bytes()) == case
        chromium.close()
    assert not errors, errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--preview")
    args = parser.parse_args()
    html = build()
    if args.write:
        DEMO.write_bytes(html)
    assert html == DEMO.read_bytes()
    if args.browser:
        browser(args.preview)
    print("Delegation Lab verified")
