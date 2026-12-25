"""Keep routine CI offline. Exercise worker responses without downloading model weights."""
import json
from pathlib import Path
from urllib.parse import urljoin

from check_deploy import check_deploy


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
        advance(6)
        page.click("#begin-tests")

        def trial(n):
            page.get_by_text(f"Step {n} of 7", exact=True).wait_for()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        def test_next(n):
            page.click("#next")
            trial(n)

        trial(1)
        assert 'Bee $& · $120' in page.inner_text("#profile")
        connections = page.evaluate("calls.filter(c => c.type === 'connect').length")
        test_next(2)
        assert page.input_value("#expect") == "Zoom"
        assert "birds" in page.input_value("#case")
        page.evaluate("window.reply = '<b>bad</b>'")
        test_next(3)
        assert page.inner_text("#trial-reply") == "<b>bad</b>"
        with page.expect_download() as mismatch:
            page.click("#save-report")
        failed = json.loads(mismatch.value.path().read_bytes())
        assert failed["orders"] == 0 and failed["actual"] is None and "bad" not in str(failed)
        test_next(2)
        page.evaluate("window.reply = 'Zoom.'")
        test_next(3)
        assert "$120" in page.inner_text("#hint")
        test_next(4)
        assert "$121" in page.inner_text("#preview")
        test_next(5)
        assert "R-2" in page.inner_text(".ticket")
        assert page.locator(".choice").first.bounding_box()["height"] < 125
        for fix in ("0", "2"):
            page.check(f'[name="fix"][value="{fix}"]')
            test_next(5)
            assert page.inner_text("#hint")
        page.check('[name="fix"][value="1"]')
        test_next(6)
        assert "R-2" not in page.inner_text(".ticket")
        test_next(7)
        assert "4 of 4" in page.inner_text("#title")
        assert page.evaluate("calls.filter(c => c.type === 'connect').length") == connections
        with page.expect_download() as saved_report:
            page.click("#save-report")
        data = json.loads(saved_report.value.path().read_bytes())
        assert data["mode"] == "live" and data["budget"] == 120 and data["actual"] == "Zoom"
        assert "Bee" not in str(data) and "birds" not in str(data)
        assert data["blocked"]["calls"] == []
        for key, count in (("normal", 1), ("repaired", 1), ("comparison", 2)):
            result = data[key]
            assert result["orders"] == count and result["price"] == 120
            assert result["pass"] is (count == 1)
            assert result["calls"][-1]["reply"]["receipt"] == result["answer"]
        assert page.locator("#begin-deploy").get_attribute("href") == "deploy.html"
        test_next(2)
        assert page.input_value("#expect") == "Pocket"
        page.go_back()
        step(6)
        page.click("#restart")
        page.click('#confirm button[value="yes"]')
        step(1)
    page.goto(urljoin(root, "index.html"))
    page.click('.follow-on a[href="llm.html#test"]')
    trial(1)
    page.evaluate("window.fail = true")
    test_next(1)
    assert "Couldn’t run" in page.inner_text("#hint")
    page.click("#example")
    trial(2)
    for label, sample in (("Pocket", "first"), ("Zoom", "last")):
        page.click(f".samples button:{sample}-child")
        test_next(3)
        assert page.inner_text("#trial-reply") == label
        for n in (4, 5):
            test_next(n)
        page.check('[name="fix"][value="1"]')
        test_next(6)
        test_next(7)
        assert "Recorded suggestion" in page.inner_text("#preview")
        test_next(2)
    assert page.evaluate("calls.length") == 1
    page.goto(urljoin(root, "deploy.html"))
    assert "Recorded answer" in page.inner_text("#source")
    page.close()
    check_deploy(browser, root, data)
    assert not errors, errors
