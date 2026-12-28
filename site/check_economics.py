"""Check the illustrated shift, full review queue, prices and reusable plan."""
import json
from urllib.parse import urljoin


def check_economics(browser, root):
    page = browser.new_page(offline=root.startswith("file:"), reduced_motion="reduce")
    page.set_default_timeout(8000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(urljoin(root, "index.html"))
    page.locator(".economics-link").click()
    page.locator('[name="example"]').first.wait_for()
    requests = []
    page.on("request", lambda r: requests.append(r.url) if r.resource_type in
            ("xhr", "fetch", "websocket", "ping") else None)

    def advance(n):
        page.click("#next")
        page.wait_for_selector(f'#lesson[data-step="{n}"]')
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    def download(selector):
        with page.expect_download() as event:
            page.click(selector)
        return event.value.path().read_text(encoding="utf-8")

    def restart():
        page.click("#restart")
        page.click('[value="yes"]')

    def upload(data):
        page.set_input_files("#file", {"name": "plan.json", "mimeType": "application/json",
                                      "buffer": json.dumps(data).encode()})

    page.set_viewport_size({"width": 320, "height": 900})
    assert "120,000" in page.inner_text("#preview")
    advance(1)
    assert "117,600" in page.inner_text("#preview")
    page.fill("#target", "101")
    assert page.is_disabled("#next")
    page.fill("#target", "98")
    advance(2)
    assert "$11,200" in page.inner_text("#preview")
    advance(3)
    assert page.inner_text("#waiting") == "1,200"
    page.locator("#minute").press("End")
    assert page.inner_text("#waiting") == "0"
    page.fill("#staff", "121")
    page.locator("#minute").press("End")
    assert page.inner_text("#waiting") == "41"
    page.click("#cover")
    assert page.input_value("#staff") == "122"
    page.locator("#minute").press("End")
    assert page.inner_text("#waiting") == "0"
    page.fill("#staff", "140")
    advance(4)
    assert page.locator(".plan").count() == 3
    assert "$71,680" in page.inner_text("#preview")
    assert "119,040" in page.inner_text("#preview")
    assert "$36,000 more" in page.inner_text("#preview")
    page.click('[data-size="100"]')
    assert "106,000 tasks" in page.inner_text("#preview")
    page.fill("#agents", "10001")
    assert page.is_disabled("#next")
    page.fill("#agents", "750")
    assert page.locator(".plan").count() == 4
    page.locator('[data-size="1000"]').press("Enter")
    advance(5)
    assert "1 of 4" in page.inner_text("#preview")
    page.locator(".scenario summary").last.click()
    assert "40,000" in page.inner_text("#preview") and "9,940" in page.inner_text("#preview")
    page.fill("#volume", "100")
    page.fill("#fault", "8")
    assert "4 of 4" in page.inner_text("#preview")
    page.fill("#volume", "150")
    page.fill("#fault", "15")
    advance(6)
    assert "9 workdays" in page.inner_text(".verdict")
    assert "$29,504" in page.inner_text("#preview")
    brief = download("#report")
    assert "119,040 successful" in brief and "Both changes" in brief
    saved = json.loads(download("#save"))
    assert saved["inputs"]["agents"] == 1000
    assert saved["inputs"]["price"] == 0.03
    assert saved["inputs"]["wage"] == 54

    restart()
    page.set_viewport_size({"width": 1360, "height": 850})
    page.click("#restore summary")
    upload(dict(saved, inputs=dict(saved["inputs"], duration=0)))
    page.wait_for_selector("#hint:not(:empty)")
    assert "Minutes per task" in page.inner_text("#hint")
    upload(dict(saved, inputs=dict(saved["inputs"], extra="private"), results="wrong"))
    page.wait_for_selector('#lesson[data-step="6"]')
    assert json.loads(download("#save")) == saved
    assert download("#report") == brief
    advance(4)
    page.click('#path button:nth-child(4)')
    page.fill("#staff", "0")
    page.fill("#fail", "100")
    advance(4)
    assert "None" in page.inner_text("#pick")
    assert "No successes" in page.inner_text("#plans")
    advance(5)
    page.fill("#fault", "100")
    assert "No completed tasks" in page.inner_text("#preview")
    advance(6)
    assert "No payback" in page.inner_text(".verdict")
    empty = download("#report")
    assert not any(t in empty for t in ("Infinity", "NaN", "undefined"))

    for name, size in [("invoice", 100), ("it", 10000)]:
        restart()
        page.check(f'[value="{name}"]')
        for n in range(1, 7):
            advance(n)
        assert json.loads(download("#save"))["inputs"]["agents"] == size

    # Cross-check the minimum roster against the forward event simulation.
    page.evaluate("""base => {
        for (const duration of [1, 3, 17, 210, 419, 420]) {
          for (const review of [1, 6, 17, 60]) {
            for (const fail of [0, 1, 9, 100]) {
              const x={...base,duration,review,fail};
              const r=Economics.simulate(x);
              if (r.success+r.unstarted+r.unresolved+r.waiting!==x.demand ||
                  r.waiting+r.reviewed!==r.escalated ||
                  r.people+r.fixed+r.llm!==r.daily ||
                  Economics.simulate({...x,staff:r.needed}).waiting!==0 ||
                  (r.needed && !Economics.simulate({...x,staff:r.needed-1}).waiting))
                throw Error(JSON.stringify(x));
            }
          }
        }
        const x={...base,demand:10,agents:10,duration:420,fail:100,recovery:100,staff:10,review:60};
        const r=Economics.simulate(x);
        if (r.success!==10 || r.needed!==10 || r.queue.at(-1)!==0)
          throw Error("Reviews finishing exactly at closing must count.");
        if (Economics.simulate({...x,baseline:0}).payback!==null ||
            Economics.simulate({...x,baseline:1000,setup:0}).payback!==0)
          throw Error("Payback boundary mismatch");
    }""", saved["inputs"])
    assert not requests and not errors, (requests, errors)
    page.close()
