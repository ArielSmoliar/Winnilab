"""Rebuild the pilot worksheet and check downloaded files against its audit contract."""
from argparse import ArgumentParser
from base64 import b64encode
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from audit import read, validate

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEMO = ROOT / "docs/demos/m15.html"


def build():
    logo = b64encode((ROOT / "src/winnilab/viewer/winni.png").read_bytes()).decode()
    return ((HERE / "index.html").read_text(encoding="utf8")
            .replace("@LOGO@", "data:image/png;base64," + logo)
            .replace("@STYLE@", (HERE / "style.css").read_text(encoding="utf8"))
            .replace("@SCRIPT@", (HERE / "worksheet.js").read_text(encoding="utf8")).encode())


def browser_check(preview):
    from playwright.sync_api import sync_playwright, expect
    with sync_playwright() as pw, TemporaryDirectory() as tmp:
        browser = pw.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        page = browser.new_page()
        page.context.set_offline(True)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda req: errors.append(req.url)
                if req.url.startswith(("http:", "https:")) else None)
        page.set_default_timeout(6000)
        page.goto(DEMO.as_uri())

        def fits():
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert page.locator(".panel").evaluate_all("els=>els.every(x=>x.scrollWidth<=x.clientWidth)")

        def download(name):
            with page.expect_download() as saved:
                page.click("#export")
            path = Path(tmp) / name
            saved.value.save_as(path)
            return validate(read(path))

        for width in (1300, 1012, 800, 711, 390, 320):
            page.set_viewport_size(dict(width=width, height=850))
            fits()
            assert page.inner_text("#time") == "17 min"
            if width == 1300 and preview:
                page.screenshot(path=preview)
            page.press("#reuse", "Enter")
            fits()
            assert page.inner_text("#status") == "Ready for private review"
            page.reload()
        page.click("#reuse")
        example = download("practice.json")
        assert example["practice"] and len(example["ci"]) == 2
        page.click("#blank")
        assert not page.is_checked("#consent") and not page.is_visible("#reuse")
        page.click("#export")
        assert "assigned" in page.inner_text("#notice")
        page.fill("#team", "T-0005")
        page.check("#existing")
        page.click("#add")
        page.fill("input[aria-label='Attempt 1 Minutes']", "12")
        page.select_option("select", "pass")
        page.check("#consent")
        own = download("private.json")
        assert not own["practice"] and own["existing"] and own["consent"]
        assert own["attempts"][0]["minutes"] == 12
        page.on("dialog", lambda d: d.accept())
        page.click("#blank")
        page.set_input_files("#file", str(Path(tmp) / "private.json"))
        expect(page.locator("#team")).to_have_value("T-0005")
        page.click("#job")
        page.click("#export")
        assert "numeric" in page.inner_text("#notice")
        page.set_input_files("#file", {"name": "bad.json", "mimeType": "application/json",
                                     "buffer": b'{"team":"<img>"}'})
        expect(page.locator("#notice")).to_contain_text("valid worksheet")
        assert page.input_value("#team") == "T-0005"
        browser.close()
        assert not errors, errors


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--preview")
    args = parser.parse_args()
    html = build()
    if args.write:
        DEMO.write_bytes(html)
    if html != DEMO.read_bytes():
        raise SystemExit("Pilot worksheet changed. Review before rebuilding.")
    if args.browser:
        browser_check(args.preview)
    print("Verified pilot worksheet")
