"""Verify the two-shift lesson, local file boundary and hand-calculated queue results."""
from urllib.parse import urljoin


def check_production(browser, root):
    page = browser.new_page(offline=root.startswith("file:"), reduced_motion="reduce")
    page.set_default_timeout(6000)
    errors, requests = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(urljoin(root, "index.html#playground"))
    assert page.locator('#enterprises a[href="production.html"]').count() == 1
    page.locator(".production-link").click()
    page.wait_for_selector("#description")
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

    def supply(body):
        page.set_input_files("#file", {"name": "private.csv", "mimeType": "text/csv",
                                       "buffer": body.encode()})

    def reset():
        page.click("#restart")
        page.click('[value="yes"]')
        page.wait_for_selector("#description")

    # A single worker and a late arrival. Delayed handoffs join the human queue
    # when ready, so a later direct request can start first.
    assert page.evaluate("""() => {
        const x = {...Production.defaults(), staff:1, wage:60, duration:5,
                   share:50, handoff:100, agents:1};
        const data = {team:1, early:[{work:4}], later:[{at:476},{at:477}]};
        const plain=Production.replay(data,x), assisted=Production.replay(data,x,true);
        return [plain.rows.map(r=>r.end),plain.overtime,plain.cents,
                assisted.rows.map(r=>r.end),assisted.overtime,assisted.cents];
    }""") == [[480, 484], 4, 48400, [485, 481], 5, 48910]
    # No second-shift answers enter the simulation.
    assert page.evaluate("""() => {
        const a=Production.parse(Production.sample()), b=Production.parse(Production.sample(true));
        const x=Production.defaults();
        return JSON.stringify(Production.replay(a,x))===JSON.stringify(Production.replay(b,x));
    }""")
    page.fill("#goal", "0")
    assert page.is_disabled("#next")
    page.fill("#goal", "30")
    advance(1)
    advance(2)
    page.locator("#clock").press("End")
    assert "8h 0m" in page.inner_text("#clockText")
    advance(3)
    assert page.locator(".pass").count() == 3
    assert "66.67%" in page.inner_text("#preview")
    advance(4)
    page.fill("#share", "0")
    assert "0 requests went to AI" in page.inner_text("#preview")
    page.fill("#share", "50")
    advance(5)
    assert "$974.00" in page.inner_text("#preview")
    advance(6)
    assert "3 of 4" in page.inner_text("#preview")
    page.click("#adjust")
    assert "4 of 4" in page.inner_text("#preview")
    page.click("#adjust")
    advance(7)
    brief = download("#report")
    assert "Revise the plan" in brief and "Practice only" in brief and "71.15%" in brief
    advance(4)
    reset()

    page.set_viewport_size({"width": 320, "height": 740})
    advance(1)
    page.check('[value="slow"]')
    for n in range(2, 8):
        advance(n)
        if n == 3:
            assert page.locator(".miss").count() == 3
        if n > 3:
            assert "practice only" in page.inner_text("#preview")
    assert "Recheck the baseline" in download("#report")
    reset()
    page.fill("#description", "Local rehearsal")
    advance(1)
    page.check('[value="file"]')
    assert page.is_disabled("#next")
    sample = download("#template")
    assert sample.startswith("shift,minute,work,wait,people") and len(sample.splitlines()) == 241
    for bad, message in [
        (sample.replace("people", "people,name"), "five headings"),
        (sample.replace("1,0,10", "1,0,secret"), "Row 2"),
        (sample.replace(",4\n", ",2\n", 1), "same team"),
        (sample.replace(",4\n", ",1\n"), "simultaneous"),
        (sample.split("\n2,")[0], "Shift 2 needs"),
        ("0"*1000001, "under 1 MB"),
    ]:
        supply(bad)
        page.locator("#hint").get_by_text(message, exact=False).wait_for()
        assert page.is_disabled("#next") and "secret" not in page.inner_text("main")
    supply(sample.replace("\n", "\r\n"))
    page.wait_for_selector("#next:enabled")
    for n in range(2, 8):
        advance(n)
    brief = download("#report")
    assert "Local rehearsal" in brief and "Local CSV" in brief
    assert "private.csv" not in brief and "1,0,10,0,4" not in brief
    reset()
    assert "Local rehearsal" not in page.input_value("#description")
    assert not errors and not requests, (errors, requests)
    page.close()
