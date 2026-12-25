"""Test the public-file export and guided instructions without writing to GitHub."""
import json
from urllib.parse import urljoin


def check_deploy(browser, root, report):
    page = browser.new_page(offline=root.startswith("file:"), reduced_motion="reduce")
    page.set_default_timeout(8000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def fits():
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    def advance(n):
        page.click("#next")
        page.get_by_text(f"Step {n} of 7", exact=True).wait_for()
        fits()

    def upload(data):
        page.set_input_files("#import", {"name": "test.json", "mimeType": "application/json",
                                         "buffer": json.dumps(data).encode()})

    for width in (320, 390, 820, 1360):
        page.set_viewport_size({"width": width, "height": 900})
        page.goto(urljoin(root, "index.html"))
        page.click('.follow-on a[href="deploy.html"]')
        page.wait_for_selector("#name")
        fits()
        if not page.is_visible("#import"):
            page.click("#import-options summary")
        upload({**report, "budget": 200})
        page.wait_for_function("document.querySelector('#hint').innerText.includes('didn’t match')")
        upload(report)
        page.wait_for_function("document.querySelector('#hint').innerText.includes('report loaded')")
        assert "$120" in page.inner_text("#source")
        page.fill("#name", "</script>")
        advance(1)
        name = 'Bee $& "Moon"'
        page.fill("#name", name)
        advance(2)
        assert page.inner_text("#identity") == name
        with page.expect_download() as dl:
            page.click("#download")
        export = dl.value.path().read_text(encoding="utf-8")
        assert dl.value.suggested_filename == "index.html" and "winnilab.lesson" not in export
        assert "winnilab.shopping" not in export and "__PUBLIC_CONFIG__" not in export
        assert 'data:image/png' in export and 'api.openai.com' not in export
        with page.expect_popup() as child:
            page.get_by_text("Preview my page", exact=True).click()
        demo = child.value
        demo.on("pageerror", lambda e: errors.append(str(e)))
        assert demo.inner_text("#identity") == name and "$120" in demo.inner_text("#budget")
        demo.evaluate("""window.Worker = class {
            postMessage(msg) {
                const data = msg.type === "connect" ? {type:"ready"} : {type:"answer", text:window.answer};
                this.onmessage({target:this, data});
            }
            terminate() {}
        }; void 0""")
        demo.evaluate('window.answer = "Pocket"')
        demo.click("#run")
        demo.select_option("#delivery", "lost")
        demo.click("#approve")
        code = demo.inner_text("#stamp").split()[-1]
        assert code.endswith("-R1") and "1 simulated order" in demo.inner_text("#result")
        demo.select_option("#delivery", "unknown")
        demo.click("#approve")
        assert "Paused" in demo.inner_text("#result") and demo.is_hidden("#stamp")
        demo.click("#wildlife")
        demo.evaluate('window.answer = "Zoom"')
        demo.click("#run")
        demo.click("#approve")
        assert "Over budget" in demo.inner_text("#result")
        demo.evaluate('window.answer = "Other"')
        demo.click("#run")
        assert demo.is_hidden("#decision")
        demo.close()
        advance(2)
        page.check("#done")
        advance(3)
        page.fill("#repo", "https://github.com.invalid/user/demo")
        advance(3)
        page.fill("#repo", "https://github.com/Example/camera-shopper/")
        advance(4)
        page.reload()
        assert page.inner_text("#counter") == "Step 4 of 7"
        page.check("#done")
        advance(5)
        assert page.locator("#preview a.primary").get_attribute("href").endswith("/settings/pages")
        page.check("#done")
        advance(6)
        page.check("#done")
        page.fill("#code", "wrong")
        advance(6)
        page.fill("#code", code)
        advance(7)
        assert page.inner_text("#public-link") == "https://example.github.io/camera-shopper/"
        page.click("#restart")
        page.click('#confirm button[value="yes"]')
        page.wait_for_selector("#name")
    page.close()
    assert not errors, errors
