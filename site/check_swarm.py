"""Exercise the beginner journey and verify the enterprise model and exports."""
import csv
import json
from urllib.parse import urljoin


def check_swarm(browser, root):
    page = browser.new_page(offline=root.startswith("file:"), reduced_motion="reduce")
    page.set_default_timeout(12000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(urljoin(root, "index.html"))
    page.click(".swarm-link")
    page.wait_for_selector("#mission")

    def advance(n):
        page.click("#next")
        page.wait_for_selector(f'#lesson[data-step="{n}"]')
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    def download(button):
        with page.expect_download() as event:
            page.click("#" + button)
        return event.value.path()

    def reset():
        page.click("#restart")
        page.click('[value="yes"]')
        page.wait_for_selector("#mission")
        assert page.is_checked("[value=small]")

    page.set_viewport_size({"width": 320, "height": 780})
    advance(1)
    page.fill("#leads", "2")
    advance(1)
    assert page.locator("#leads:invalid").count()
    page.fill("#leads", "1")
    advance(2)
    page.fill("#cases", "100001")
    advance(2)
    page.fill("#cases", "6")
    advance(3)
    advance(4)
    assert "Outdated" in page.inner_text("#case")
    page.click("#nextEvent")
    assert "Agent 1" in page.inner_text("#event")
    page.locator("#cursor").press("End")
    assert "30 days" in page.inner_text("#event")
    page.click("#slow")
    assert page.input_value("#caseId") == "6"
    page.click("#affected")
    assert page.input_value("#caseId") == "1"
    advance(5)
    assert page.input_value("#changeKey") == "memory"
    page.select_option("#newValue", "copy")
    advance(5)
    assert "different" in page.inner_text("#hint")
    page.select_option("#newValue", "shared")
    advance(6)
    assert "Corrected" in page.inner_text("#case")
    page.select_option("#view", "original")
    assert "Outdated" in page.inner_text("#case")
    before, after = json.loads(download("download").read_text())["runs"]
    assert before["stats"]["elapsed"] == 32 and before["stats"]["stale"] == 4
    assert after["stats"]["elapsed"] == 33 and after["stats"]["stale"] == 0
    assert after["stats"]["fixed"] == 2
    assert before["case"]["end"] == 7 and after["case"]["end"] == 10
    assert before["stats"]["passed"] == 1 and after["stats"]["passed"] == 5
    page.click("#adopt")
    advance(5)
    assert page.input_value("#changeKey") == "routing"
    page.select_option("#changeKey", "agents")
    page.fill("#newValue", "8")
    advance(6)
    assert "4 → 8" in page.inner_text("#instructions")
    page.click("#restart")
    page.click('[value="cancel"]')
    assert page.is_visible("#adopt")
    reset()

    page.set_viewport_size({"width": 820, "height": 935})
    page.select_option("#mission", "invoices")
    page.check("[value=large]")
    for n in range(1, 7):
        advance(n)
    original, changed = json.loads(download("download").read_text())["runs"]
    assert original["config"]["cases"] == 100000
    assert original["stats"]["active"] == 10000
    assert original["stats"]["stale"] > 0 and changed["stats"]["stale"] == 0
    page.click("#agentPanel summary")
    page.fill("#agentId", "10000")
    page.locator("#agentId").press("Tab")
    assert "Find the approver" in page.inner_text("#work")
    page.click("#lastCase")
    assert int(page.input_value("#caseId")) > 0
    page.fill("#caseId", "100000")
    page.locator("#caseId").press("Tab")
    assert "100,000" in page.inner_text("#event")
    with download("workers").open() as f:
        rows = csv.DictReader(f)
        for run in [original, changed]:
            batch = [next(rows) for _ in range(10000)]
            assert sum(int(row["assignments"]) for row in batch) == 500000
            assert sum(int(row["busy_s"]) for row in batch) == run["stats"]["busy"]
        assert next(rows, None) is None
    with download("csv").open() as f:
        rows = csv.DictReader(f)
        for run in [original, changed]:
            assert sum(next(rows)["met_goal"] == "true" for _ in range(100000)) == run["stats"]["passed"]
        assert next(rows, None) is None
    reset()

    page.set_viewport_size({"width": 1360, "height": 915})
    page.select_option("#mission", "rollout")
    page.check("[value=enterprise]")
    advance(1)
    page.check("[value=pooled]")
    advance(2)
    page.check("[value=serial]")
    page.click("#controls summary")
    page.fill("#duration0", "6")
    advance(3)
    page.fill("#change", "0")
    advance(4)
    run = json.loads(download("download").read_text())["runs"][0]
    assert run["config"]["agents"] == 3000 and run["stats"]["stale"] == 0
    assert run["config"]["times"][0] == 6
    stages = run["case"]["stages"]
    assert all(b["start"] >= a["end"] for a, b in zip(stages, stages[1:]))

    # A single case takes one second to delegate, five for the longest
    # parallel task and one to combine. Serial tasks take 3 + 5 + 2.
    sample = page.evaluate("""() => {
        const p = {...Swarm.defaults(),cases:1,change:0,deadline:7};
        const run = config => Swarm.run({...p,...config}).stats;
        return [run({}),run({order:"serial"}),run({change:6}),run({change:7}),
                run({cases:3,rate:1,agents:12,leads:3})];
    }""")
    assert sample[0]["elapsed"] == 7 and sample[0]["passed"] == 1
    assert sample[1]["elapsed"] == 12 and sample[1]["late"] == 1
    assert sample[2]["stale"] == 1 and sample[3]["stale"] == 0
    assert sample[4]["elapsed"] == 9 and sample[4]["p95"] == 7
    assert not errors, errors
    page.close()
