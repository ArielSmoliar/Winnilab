"""Rebuild the enterprise month and exercise every policy and finding."""
from argparse import ArgumentParser
from base64 import b64encode
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEMO = ROOT / "docs/demos/m20.html"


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
            assert page.locator("dialog[open], #content, #calendar, .panel").evaluate_all(
                "els => els.every(e=>e.scrollWidth<=e.clientWidth)")

        for width in (1360, 975, 780, 390, 320):
            page.set_viewport_size({"width":width,"height":860})
            page.click("#cached")
            page.select_option("#scenario","month")
            assert page.inner_text("#unauthorized") == "$1,200"
            fits()
            if preview and width in (1360,320):
                page.screenshot(path=f"{preview}-{width}.png", full_page=True)
            page.press("#guarded","Enter")
            assert page.inner_text("#unauthorized") == "$0" and page.inner_text("#missed") == "1"
            fits()
            for button in ("#guide", "#orders", "#details", "#ledger"):
                page.click(button)
                fits()
                page.keyboard.press("Escape")

        page.set_viewport_size({"width":1360,"height":860})
        for case in data["cases"]:
            page.select_option("#scenario",case["id"])
            for policy in ("cached","guarded"):
                page.click("#"+policy)
                run=case[policy]
                assert int(page.inner_text("#duplicates")) == run["metrics"]["duplicate_orders"]
                assert page.locator("[data-day]").count()==30
                for i, violation in enumerate(run["violations"]):
                    page.click(f'[data-violation="{i}"]')
                    page.click("#details")
                    rows=json.loads(page.inner_text("#content pre"))
                    assert {violation["event"],violation["handoff"]} <= {e["id"] for e in rows}
                    page.click("#close")
                counts=page.evaluate("""() => Array.from(document.querySelectorAll('[data-day]'), b=>{
                    b.click();return document.querySelectorAll('#inspector .event').length
                })""")
                assert counts == [sum(e["day"]==d for e in run["events"]) for d in range(1,31)]
            with page.expect_download() as saved:
                page.click("#download")
            assert json.loads(saved.value.path().read_bytes())==case["config"]
        browser.close()
    assert not errors, errors


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--preview")
    args = parser.parse_args()
    data=json.loads(DEMO.with_suffix(".json").read_bytes())
    content=build(data)
    if args.write:
        DEMO.write_bytes(content)
    if DEMO.read_bytes()!=content:
        raise SystemExit("Unexpected Enterprise Lab changes. Review before updating.")
    if args.browser:
        check_browser(data,args.preview)
        print("Enterprise Lab verified across all eight runs, five viewport sizes and configuration exports.")
