"""Verify saved Fork Lab examples and optionally test the offline interactions."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from fork_demo.build import DATA, DEMO, build


def check_browser(data):
    from playwright.sync_api import sync_playwright

    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        page = browser.new_page()
        page.context.set_offline(True)
        page.set_default_timeout(4000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: errors.append(r.url)
                if r.url.startswith(("http:", "https:")) else None)
        page.goto(DEMO.as_uri())

        def fits():
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert page.locator("dialog[open]").evaluate_all(
                "list=>list.every(el => el.scrollWidth<=el.clientWidth)")

        for width in (1300, 1040, 800, 390, 320):
            page.set_viewport_size({"width": width, "height": 850})
            page.select_option("#scenario", "0")
            fits()
            assert page.inner_text("#branch-verdict") == "Pass"
            page.click("[data-filter=unmatched]")
            assert page.locator("[data-operation]").count() == 1
            page.click("[data-operation='kit-42:retry']")
            assert "No matching operation" in page.inner_text("#content")
            fits()
            page.keyboard.press("Escape")
            page.press("[data-policy=retry]", "Enter")
            assert "reproduces" in page.inner_text("#headline")
            assert page.inner_text("#branch-verdict") == "Fail"
            page.select_option("#scenario", "2")
            assert "request.receipts[0]" in page.inner_text("#mismatches")
            assert page.inner_text("#branch-verdict") == "Stopped"
            fits()
            for item in ("verify", "ledger", "guide", "snapshot"):
                page.click("#"+item)
                fits()
                page.click("#close")
        for i, example in enumerate(data["examples"]):
            page.select_option("#scenario", str(i))
            with page.expect_download() as saved:
                page.click("#download")
            assert json.loads(saved.value.path().read_text()) == example["case"]
            for j, checkpoint in enumerate(example["checkpoints"]):
                page.select_option("#checkpoint", str(j))
                assert page.inner_text("#origin-id") == checkpoint["id"]
                for row in checkpoint["branches"]:
                    page.click(f"[data-policy={row['policy']}]")
                    assert row["matches_fresh"] and row["branch"]["digest"] == row["fresh_digest"]
                    assert page.inner_text("#branch-verdict").lower() == row["branch"]["verdict"]
                    assert page.locator("[data-operation]").count() == len(row["alignment"])
                    fits()

        # Arbitrary service descriptions and display names must remain data.
        sample = deepcopy(data["examples"][0])
        sample["name"] = "</script><img src=x onerror=alert(1)>"
        with TemporaryDirectory() as folder:
            file = Path(folder) / "custom.html"
            file.write_text(build({"examples": [sample]}), encoding="utf-8")
            page.goto(file.as_uri())
            assert sample["name"] in page.inner_text("#context")
            assert page.locator("img").count() == 1
        browser.close()
    assert not errors, errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Refresh the reviewed HTML demo")
    parser.add_argument("--browser", action="store_true", help="Exercise Chromium interactions")
    args = parser.parse_args()
    data = json.loads(DATA.read_text(encoding="utf-8"))
    html = build(data).encode()
    if args.write:
        DEMO.write_bytes(html)
    elif DEMO.read_bytes() != html:
        raise SystemExit("Review changed evidence before rebuilding m14.html with --write")
    print("Verified the standalone Fork Lab inspector")
    if args.browser:
        check_browser(data)
        print("Verified five viewports, checkpoint forks, mismatches and downloads")
