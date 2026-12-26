"""Exercise opt-in codes, version matching, editable releases and comparisons."""
import json
from urllib.parse import urljoin

from playwright.sync_api import expect


def check_monitor(browser, root):
    page = browser.new_page(offline=root.startswith("file:"), reduced_motion="reduce")
    page.set_default_timeout(8000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def step(n):
        page.get_by_text(f"Step {n} of 7", exact=True).wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    def advance(n):
        page.click("#next")
        step(n)

    def add(text):
        page.fill("#codes", text)
        page.click("#add")

    def reset():
        page.click("#restart")
        page.click('#confirm button[value="yes"]')
        # Importing a shopper already leaves us on step 1. Wait for the
        # dialog's close handler to restore Scout before navigating away.
        expect(page.locator("#identity")).to_have_text("Scout · $150 limit · DEMO")
        step(1)

    def model(tab, reply):
        tab.evaluate("""reply => {
            window.Worker = class {
                postMessage(data) {
                    const msg = data.type === 'connect' ? {type:'ready'} : {type:'answer',text:reply};
                    this.onmessage({target:this, data:msg});
                }
                terminate() {}
            };
        }""", reply)

    for width, issue in zip((320, 390, 820, 1360), ("match", "price", "speed", "receipt")):
        page.set_viewport_size({"width": width, "height": 900})
        page.goto(urljoin(root, "shopper.html"))
        model(page, "Zoom")
        page.fill("#request", "private canary")
        page.click("#run")
        page.select_option("#rating", issue)
        code = page.inner_text("#note")
        assert code.startswith("WL1:DEMO:") and "private" not in code
        page.goto(urljoin(root, "index.html"))
        page.click('.follow-on a[href="monitor.html"]')
        step(1)
        advance(2)
        advance(2)
        add(code + "\n" + code + "\nWL1:INVALID:2-3:receipt:4:good\nbad")
        assert "Added 1 reply. Skipped 3" in page.inner_text("#hint")
        page.reload()
        step(2)
        assert "1 reply" in page.inner_text("#preview")
        advance(3)
        advance(4)
        page.check(f'[name="change"][value="{issue}"]')
        advance(5)
        assert page.locator(".check .good").count() == 3
        with page.expect_download() as dl:
            page.click("#download")
        export = dl.value.path().read_bytes()
        assert code.encode() not in export and b'private canary' not in export
        with page.expect_popup() as child:
            page.get_by_text("Preview this version").click()
        demo = child.value
        # The popup may still be on about:blank when the event fires.
        demo.locator("#run").wait_for(state="attached")
        demo.on("pageerror", lambda e: errors.append(str(e)))
        if issue == "speed":
            demo.click("#compact")
        else:
            model(demo, "Zoom" if issue == "price" else "Pocket")
            demo.click("#run")
            if issue in ("match", "price"):
                demo.click("#switch")
        assert ("Zoom" if issue == "match" else "Pocket") in demo.inner_text("#suggestion")
        demo.select_option("#delivery", "lost")
        demo.click("#approve")
        if issue == "receipt":
            assert "original receipt" in demo.inner_text("#result")
        if issue == "match":
            assert "No order" in demo.inner_text("#result")
        demo.select_option("#rating", "good")
        updated = demo.inner_text("#note")
        demo.close()
        advance(5)
        page.check("#confirm-step")
        advance(6)
        page.check("#confirm-step")
        advance(7)
        add(code + "\n" + updated)
        assert "Skipped 1" in page.inner_text("#hint")
        with page.expect_download() as saved:
            page.click("#report")
        summary = json.loads(saved.value.path().read_bytes())
        assert not summary["practice"] and code not in str(summary)
        assert summary["before"]["ratings"][issue] == 1 and summary["after"]["ratings"]["good"] == 1
        page.click("#next")
        page.click('#continue button[value="yes"]')
        step(2)
        assert updated.split(":")[1] in page.inner_text("#preview")
        reset()
        page.click("#controls summary")
        page.set_input_files("#import", {"name": "index.html", "mimeType":"text/html", "buffer":export})
        page.wait_for_function("document.querySelector('#hint').innerText.includes('Settings loaded')")
        assert updated.split(":")[1] in page.inner_text("#identity")
        reset()
    page.click("#practice")
    step(2)
    assert page.is_visible(".sample-flag") and not page.locator("#codes").count()
    advance(3)
    advance(4)
    page.check('[name="change"][value="match"]')
    advance(5)
    page.check("#confirm-step")
    advance(6)
    advance(7)
    assert page.is_visible(".sample-flag") and "3/6" in page.inner_text("#preview")
    advance(1)
    page.close()
    assert not errors, errors
