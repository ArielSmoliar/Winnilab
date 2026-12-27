"""Exercise the workflow guide and verify the event model offline."""
import json
from urllib.parse import urljoin


def check_workflow(browser, root):
    page = browser.new_page(offline=root.startswith("file:"), reduced_motion="reduce")
    page.set_default_timeout(8000)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(urljoin(root, "index.html"))
    page.click('a.workflow-link[href="workflow.html"]')
    page.wait_for_selector("#description")

    def advance():
        page.click("#next")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    def reset():
        page.click("#restart")
        page.click('button[value="yes"]')
        page.wait_for_selector("#description")
        assert page.input_value("#description") == ""

    advance()
    assert "Describe" in page.inner_text("#hint")
    page.fill("#description", "Three robots inspect 15 widgets in 30 seconds then package them in 2 minutes.")
    advance()
    assert page.input_value("#agents") == "3"
    assert page.input_value("#count") == "15"
    assert page.input_value("#unit") == "sec"
    assert page.input_value("#duration1") == "120"
    page.click("#add")
    page.fill("#name2", "<b>Inspect</b>")
    page.select_option("#role2", "human")
    page.fill("#count", "101")
    advance()
    assert page.locator("#count:invalid").count()
    page.fill("#count", "3")
    page.fill("#duration2", "5")
    advance()
    assert "165 sec" in page.inner_text("table")
    assert "<b>Inspect</b>" in page.inner_text("#timeline")
    assert not page.locator("#timeline b").count()
    page.click("#back")
    page.click("[data-remove='2']")
    assert page.locator(".step").count() == 2
    advance()
    assert "150 sec" in page.inner_text("table")
    advance()
    page.select_option("#change", label="Number of agents")
    page.fill("#value", "3")
    advance()
    assert "different" in page.inner_text("#hint")
    page.fill("#value", "1")
    advance()
    assert "450 sec" in page.inner_text("table")
    reset()

    for w, example, n in [(320, "Support", 4), (390, "Publishing", 4),
                          (820, "Deliveries", 2), (1360, "Refunds", 3)]:
        page.set_viewport_size({"width": w, "height": 850})
        page.click(f'[data-example="{example}"]')
        advance()
        assert page.locator(".step").count() == n
        advance()
        assert page.is_visible("#timeline")
        advance()
        advance()
        assert page.is_visible("#download")
        if example != "Refunds":
            reset()

    assert "Record found" in page.inner_text("#timeline")
    page.select_option("#run", "original")
    assert "recorded twice" in page.inner_text("#timeline")
    with page.expect_download() as download:
        page.click("#download")
    saved = download.value.path()
    data = json.loads(saved.read_text())
    assert data["original"]["stats"]["duplicates"] == 2
    assert data["changed"]["stats"]["duplicates"] == 0
    assert data["original"]["stats"]["elapsed"] == data["changed"]["stats"]["elapsed"] == 26
    advance()
    assert page.is_visible("#change")
    reset()
    page.set_input_files("#file", {"name": "bad.json", "mimeType": "application/json", "buffer": b'{}'})
    page.wait_for_selector("#hint:not(:empty)")
    page.set_input_files("#file", saved)
    assert page.input_value("#policy") == "check"
    advance()
    assert "6 / 6" in page.inner_text("table")

    # Two independent workers, a timer, then a shared reviewer. Item 2 waits
    # three minutes and misses its deadline. Totals are measured from arrival.
    plan = data["original"]["plan"]
    plan.update(count=2, agents=2, deadline=9, fault="none", every=1)
    for step, role, duration in zip(plan["steps"], ["agent", "delay", "human"], [2, 4, 3]):
        step.update(role=role, duration=duration)

    def simulate(**edits):
        return page.evaluate("p => Workflow.run(p)", {**plan, **edits})

    run = simulate()
    assert [j["end"] for j in run["items"]] == [9, 12]
    assert run["stats"]["queued"] == 3 and run["stats"]["late"] == 1
    assert simulate(gap=3)["stats"]["passed"] == 2
    assert simulate(fault="slow", at=2, wait=2)["stats"]["elapsed"] == 16
    assert simulate(fault="outage", at=0, policy="stop")["stats"]["paused"] == 2
    retry = simulate(fault="outage", at=0, policy="check")
    assert retry["stats"]["duplicates"] == 0
    assert retry["items"][0]["records"] == [0, 1, 2]
    assert retry["events"] == simulate(fault="outage", at=0, policy="check")["events"]
    plan["steps"][2]["each"] = 2
    assert simulate()["items"][0]["records"] == [0, 1]
    handoff = page.evaluate("""() => WorkflowLanguage.parse(
        "My agent reads 10 claims, classifies them and sends them to a manager for approval."
    ).plan""")
    assert [s["role"] for s in handoff["steps"]] == ["agent", "agent", "agent", "human"]
    assert handoff["count"] == 10
    assert not errors, errors
    page.close()
