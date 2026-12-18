"""Verify the saved Team Lab demo and optionally exercise it offline in Chromium."""
import argparse
import json
import os

from team_ui.build import DATA, DEMO, build


def check_browser(data):
    from playwright.sync_api import sync_playwright

    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        page = browser.new_page()
        page.context.set_offline(True)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: errors.append(r.url)
                if r.url.startswith(("http:", "https:")) else None)
        page.set_default_timeout(12000)
        page.goto(DEMO.as_uri())

        def fits():
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert page.locator("dialog[open], #content, .event").evaluate_all(
                "els=>els.every(e => e.scrollWidth<=e.clientWidth)")

        for width in (1300, 985, 800, 390, 320):
            page.set_viewport_size({"width": width, "height": 850})
            page.click("#parent")
            page.click("#race")
            assert page.inner_text("#total") == "$96"
            assert page.inner_text("#team") == "Fail"
            assert "Steps 3 and 4" in page.inner_text("#finding")
            fits()
            page.click("#conflict")
            assert "refund-482:B" in page.inner_text("#content")
            fits()
            page.keyboard.press("Escape")
            page.press("#fork", "Enter")
            assert page.inner_text("#team") == "Pass"
            assert page.inner_text("#total") == "$48"
            assert "Shared key" in page.inner_text("#finding")
            for selector in ["#ledger", "#handoff", "[data-step='7']", "#verify", "#sweep"]:
                page.click(selector)
                fits()
                page.click("#close")
            page.click("#serial")
            page.click("#parent")
            assert page.inner_text("#team") == "Pass"
            fits()

        for example in data["examples"]:
            rows = example["rows"]
            page.select_option("#fault", example["case"]["fault"])
            page.click("#sweep")
            assert page.locator(".grid button").count() == len(rows)
            page.locator(".grid button").first.click()
            assert page.input_value("#order") == "0"
            page.click("#fork")
            with page.expect_download() as saved:
                page.click("#download")
            assert json.loads(saved.value.path().read_bytes()) == rows[0]["parent"]
            # Collect every outcome in a single browser call, including the skips.
            actual = page.evaluate("""() => {
                const select=document.querySelector('#order');
                return Array.from(select.options, (option,i)=>{
                    select.selectedIndex=i;
                    select.dispatchEvent(new Event('change'));
                    return ['parent','fork'].map(id=>{
                        document.getElementById(id).click();
                        return [document.getElementById('team').textContent,
                                document.getElementById('total').textContent,
                                document.querySelectorAll('[data-step]').length,
                                document.querySelectorAll('.event.bad').length];
                    });
                });
            }""")
            for row, outcomes in zip(rows, actual, strict=True):
                for key, outcome in zip(("parent", "branch"), outcomes, strict=True):
                    run = row[key]
                    cents = sum(r["amount_cents"] for r in run["ledger"])
                    assert outcome == [run["verdict"].title(), f"${cents/100:g}",
                                       len(run["events"]), len(run["conflict"] or [])]
        browser.close()
    assert not errors, errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Rebuild Team Lab HTML")
    parser.add_argument("--browser", action="store_true", help="Exercise offline Chromium")
    args = parser.parse_args()
    data = json.loads(DATA.read_bytes())
    html = build(data).encode()
    if args.write:
        DEMO.write_bytes(html)
    if DEMO.read_bytes() != html:
        raise SystemExit("Unexpected Team Lab HTML changes. Review before updating.")
    print("Verified standalone Team Lab HTML")
    if args.browser:
        check_browser(data)
        print("Verified both policies across all orderings, five viewport sizes and parent exports")
