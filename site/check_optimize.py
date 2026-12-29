"""Exercise the architecture guide, including event timing and saved-plan replay."""
import json
from urllib.parse import urljoin


def check_optimize(browser, root):
    page = browser.new_page(offline=root.startswith("file:"), reduced_motion="reduce")
    page.set_default_timeout(6000)
    errors, requests = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(urljoin(root, "index.html#playground"))
    assert page.locator("#enterprises a[href='optimize.html']").count() == 1
    page.locator(".optimize-link").click()
    page.wait_for_selector('#lesson[data-step="0"]')
    page.on("request", lambda r: requests.append(r.url) if r.resource_type in
            ("xhr", "fetch", "websocket", "ping") else None)

    def fits():
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    def advance(n):
        page.click("#next")
        page.wait_for_selector(f'#lesson[data-step="{n}"]')
        fits()

    def download(selector):
        with page.expect_download() as event:
            page.click(selector)
        return event.value.path().read_text(encoding="utf-8")

    def supply(data):
        page.set_input_files("#file", {"name": "plan.json", "mimeType": "application/json",
                                       "buffer": json.dumps(data).encode()})

    def reset():
        page.click("#restart")
        page.click('[value="yes"]')
        page.wait_for_selector('#lesson[data-step="0"]')

    # Both jobs reach the same expert at minute 10. Expert finishes at 30
    # and 50. The single reviewer finishes at 60 and 90. Full-day charges
    # include work completed after the one-hour deadline.
    assert page.evaluate("""() => {
        const x={...Optimizer.defaults(), demand:2, quick:10, expert:20, review:30,
          quickFail:100, hardFail:100, recovery:100, quickCost:0.25, expertCost:1.5,
          hosting:1, wage:10, deadline:1, target:50, budget:86.50};
        const p={quick:2,expert:1,staff:1};
        const r=Optimizer.simulate(x,p);
        const late=Optimizer.simulate({...x,target:100},p);
        const over=Optimizer.simulate({...x,budget:86.49},p);
        const full=Optimizer.simulate({...x,deadline:8,target:100},p);
        const stuck=Optimizer.simulate({...x,expert:420},p);
        return r.pass && r.time===60 && r.resolved===1 && r.reviewed===2 &&
          r.calls===350 && r.cost===8650 && !late.pass && !over.pass &&
          full.time===90 && full.resolved===2 && !stuck.pass && stuck.second===0;
    }""")
    assert page.evaluate("""() => {
        const x=Optimizer.defaults(), rows=Optimizer.search(x);
        const [cheap,fast,most]=Optimizer.priorities.map((_,i)=>Optimizer.rank(rows,i).best);
        const good=rows.filter(r=>r.pass);
        const larger=Optimizer.search({...x,demand:10000000,people:100000});
        const lone=Optimizer.search({...x,limit:1,people:0});
        return rows.length>3000 && good.length>0 && good.every(r=>
          r.cost>=cheap.cost && r.time>=fast.time && r.resolved<=most.resolved &&
          r.cost<=x.budget*100 && r.agents<=x.limit && r.staff<=x.people &&
          r.resolved>=r.goal && r.resolved<=r.demand) &&
          larger.every(r=>!r.pass && Number.isSafeInteger(r.cost)) &&
          lone.length===2 && lone.every(r=>r.staff===0 && r.agents===1);
    }""")
    for width in (320, 820, 1360):
        page.set_viewport_size({"width": width, "height": 800})
        fits()
        advance(1)
        page.fill("#target", "101")
        assert page.is_disabled("#next") and page.inner_text("#hint")
        page.fill("#target", "98")
        assert "490,000" in page.inner_text("#preview")
        advance(2)
        page.fill("#quickFail", "0")
        assert "1,000 solved" in page.inner_text("#preview")
        page.fill("#quickFail", "15")
        advance(3)
        advance(4)
        assert "plans fit" in page.inner_text("h1")
        advance(5)
        page.check('[name="priority"][value="1"]')
        assert "minutes sooner" in page.inner_text("#preview")
        page.check('[name="priority"][value="2"]')
        assert "more on time" in page.inner_text("#preview")
        page.check('[name="priority"][value="0"]')
        advance(6)
        assert "1 of 4" in page.inner_text("#preview")
        page.click("#rescan")
        assert "4 of 4" in page.inner_text("#preview")
        fits()
        advance(7)
        if width == 1360:
            brief = download("#brief")
            assert "Pilot checklist" in brief and brief.count("· Pass ·") == 4
            plan = json.loads(download("#save"))
            assert plan["robust"] and plan["inputs"]["target"] == 98
        reset()

    page.click("#import summary")
    supply({**plan, "inputs": {**plan["inputs"], "quick": -1}})
    page.wait_for_selector("#hint:not(:empty)")
    supply({**plan, "best": {"cost": -10}})
    page.wait_for_selector("#brief")
    assert download("#brief") == brief
    advance(1)
    page.fill("#budget", "0")
    for n in (2, 3, 4):
        advance(n)
    assert "No plan fits" in page.inner_text("h1")
    assert "over budget" in page.inner_text("#controls")
    page.click("#adjust")
    page.fill("#budget", "200000")
    for n in (2, 3, 4):
        advance(n)
    assert "plans fit" in page.inner_text("h1")

    reset()
    page.check('[name="example"][value="1"]')
    for n in range(1, 7):
        advance(n)
    page.click("#rescan")
    assert "No sampled plan" in page.inner_text("#change")
    advance(7)
    assert "NO MATCH" in download("#brief")
    assert not errors and not requests, (errors, requests)
    page.close()
