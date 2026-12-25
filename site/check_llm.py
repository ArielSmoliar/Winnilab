"""Keep routine CI offline. Exercise worker responses without downloading model weights."""
from pathlib import Path
from urllib.parse import urljoin


def check_llm(browser, root):
    page = browser.new_page(offline=root.startswith("file:"), reduced_motion="reduce")
    page.set_default_timeout(5000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.add_init_script("""
        window.calls = [];
        window.Worker = class {
            postMessage(data) {
                calls.push(data);
                const response = data.type === 'connect' ? {type:'ready'} :
                    {type:'answer', text:window.reply};
                if (window.stall) return;
                this.onmessage({target:this, data:window.fail ? {type:'failed'} : response});
            }
            terminate() {}
        };
    """)

    def step(number):
        page.get_by_text(f"Step {number} of 6", exact=True).wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    def advance(number):
        page.click("#next")
        step(number)

    files = Path(__file__).parent / "playground"
    first = (files / "shopper.py").read_text(encoding="utf-8")
    extension = (files / "llm_extension.py").read_text(encoding="utf-8")
    imported = first.replace('NAME = "Scout"', 'NAME = "Bee $&"').replace("BUDGET = 150", "BUDGET = 120")
    for width in (320, 390, 820, 1360):
        page.set_viewport_size({"width": width, "height": 850})
        page.goto(urljoin(root, "index.html"))
        page.click('.follow-on a[href="llm.html"]')
        step(1)
        page.click("#controls summary")
        for src in (imported + "\nprint(123)", imported):
            page.set_input_files("#import", {"name": "my_agent.py", "mimeType": "text/plain",
                                              "buffer": src.encode()})
            page.wait_for_function("document.querySelector('#hint').innerText.length > 0")
            if src != imported:
                assert "unchanged" in page.inner_text("#hint")
                page.evaluate("document.querySelector('#hint').textContent = ''")
        assert "Bee $& · $120" in page.inner_text("#profile")
        advance(2)
        page.click("#cloud > summary")
        step(2)
        with page.expect_download() as download:
            page.click("#download")
        source = download.value.path().read_text(encoding="utf-8")
        assert source.endswith(extension)
        assert imported.split('\nif __name__ ==')[0].split('\n', 1)[1] in source
        compile(source, "my_llm_agent.py", "exec")
        assert page.evaluate("calls.length") == 0
        page.evaluate("window.stall = true")
        advance(2)
        page.click("#back")
        assert "Cancelled" in page.inner_text("#hint")
        page.evaluate("window.stall = false; window.fail = true")
        advance(2)
        assert "Couldn’t run" in page.inner_text("#hint")
        page.evaluate("window.fail = false")
        advance(2)
        advance(3)
        page.fill("#request", "sk-test")
        advance(3)
        assert page.evaluate("calls.length") == 3
        page.click(".samples button:first-child")
        page.evaluate("window.reply = '<b>Pocket</b>'")
        advance(4)
        assert page.inner_text("#reply") == "<b>Pocket</b>"
        assert page.evaluate("calls.at(-1).prompt.includes('lightweight camera for travel.')")
        advance(3)
        page.evaluate("window.reply = 'Pocket'")
        advance(4)
        advance(5)
        for value, outcome in (("normal", "Receipt confirmed"), ("lost", "Receipt confirmed"),
                               ("unknown", "Paused for help"), ("expensive", "Over budget")):
            page.select_option("#delivery", value)
            advance(5)
            assert outcome in page.inner_text("#verdict")
            assert "R-2" not in page.inner_text("#trace")
        advance(6)
        advance(3)
        page.click(".samples button:last-child")
        page.evaluate("window.reply = 'Zoom.'")
        advance(4)
        advance(5)
        advance(5)
        assert "No orders" in page.inner_text("#trace")
        page.click("#restart")
        page.click('#confirm button[value="yes"]')
        step(1)
    page.close()
    assert not errors, errors
